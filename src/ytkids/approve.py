"""Approved-content mode: vet the tiles the YouTube Kids Android app shows in "Parent approval mode" and
approve the good ones, one video at a time. Reads the screen as text (uiautomator dump), not screenshots.

Environment: YTKIDS_ADB (path to adb, default "adb"), YTKIDS_ADB_SERIAL (default 127.0.0.1:6610),
YTKIDS_ADB_PORT (adb server port, optional). The parent signs in and opens "Parent approval mode" first.
"""
import html
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import config, review, youtube
from .language import title_languages
from .rules import categories, flags as video_flags, is_bad
from .transcript import speech

MAX_MINUTES = 25
# Not approved from the browse tabs: seasonal/horror words, toy/prank/clickbait formats, hashtags, music videos.
SKIP = re.compile(r"ghost|halloween|monster|zombie|candy|surprise|fifa|highlights|lunar|santa|christmas|trailer|"
                  r"vevo|official video|\bmv\b|challenge|unbox|\btoys?\b|review|slime|prank|spider|witch|dragon|"
                  r"battle|fight|\bshorts?\b|#", re.I)
LEARN = re.compile(r"numberblocks|alphablocks|abc|learn|count|phonics|chữ|số|dạy|học|alphabet|colors?|shapes?", re.I)
LONG_FLAGS = {"over_20_min", "long_no_chapters"}
TABS = ("Shows", "Music", "Learning", "Explore")  # not "All"/"Collections": their "+" approves whole collections
MODE = "Parent approval mode"
TO_CHANNEL = "double tap to navigate to channel"


class WrongScreen(RuntimeError):
    """The app is not where we think it is. Stop instead of tapping blindly."""


def minutes(duration):
    """'1:02:03' -> 62.05, '4:13' -> 4.2"""
    p = [int(x) for x in duration.split(":")]
    return (p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]) / 60


def parse_tiles(xml_text):
    """Tiles from a uiautomator dump: {title, dur, approved, bounds}. A tile starts at its 'Approve video'
    ('+') or 'Video Approved' marker; its duration and title text follow in document order."""
    out, cur = [], None
    for n in ET.fromstring(xml_text).iter("node"):
        desc, text = n.get("content-desc", ""), n.get("text", "")
        if desc in ("Approve video", "Video Approved"):
            cur = {"approved": desc == "Video Approved", "bounds": box(n)}
            out.append(cur)
        elif cur is not None and text and "dur" not in cur and re.fullmatch(r"\d+:\d+(:\d+)?", text):
            cur["dur"] = text
        elif cur is not None and "dur" in cur and "title" not in cur and text \
                and text not in ("Home", "Search", "Your stuff", "Profile", "Parent approval mode"):
            cur["title"], cur["at"] = text, box(n)
    return [t for t in out if "title" in t]


def title_screen(title, dur):
    """Cheap pre-check before any network call. -> reason it fails, or None."""
    if minutes(dur) > MAX_MINUTES:
        return "longer than 25 minutes"
    if SKIP.search(title) or categories(title) or is_bad(title):
        return "title"
    return None


def box(node):
    return list(map(int, re.findall(r"\d+", node.get("bounds", "")))) or [0, 0, 0, 0]


def find(xml_text, label):
    """Bounds of the node whose content-desc (preferred, it is the whole button) or text is `label`, or None."""
    nodes = list(ET.fromstring(xml_text).iter("node"))
    for attr in ("content-desc", "text"):
        for n in nodes:
            if n.get(attr) == label:
                return box(n)
    return None


def on_browse(xml_text):
    """Browsing in approval mode: the mode banner and the selected Home button. A playing video or the search
    page lacks one of them."""
    home = [n for n in ET.fromstring(xml_text).iter("node") if n.get("content-desc") == "Home"]
    return (bool(find(xml_text, MODE)) and bool(home) and home[0].get("selected") == "true"
            and channel_title(xml_text) is None)  # a channel page keeps Home selected too


def channel_title(xml_text):
    """Name on a channel page, None on any other screen."""
    return next((n.get("text") for n in ET.fromstring(xml_text).iter("node")
                 if n.get("resource-id", "").endswith("/channel_title")), None)


def tappable(bounds, xml_text):
    """Centre of a "+" that nothing covers: above the mode banner and clear of the floating menu button."""
    x, y = (bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2
    banner, menu = find(xml_text, MODE), find(xml_text, "Approve content menu")
    if not banner or y >= banner[1] - 10 or y < 10:
        return None
    if menu and menu[0] - 10 <= x <= menu[2] + 10 and menu[1] - 10 <= y <= menu[3] + 10:
        return None
    return x, y


class Phone:
    """Every tap goes to a label read from the current screen, never to a fixed position: the app lays itself
    out differently in a window and in fullscreen (Home moves from x=584 to x=240)."""

    def __init__(self):
        self.adb = os.environ.get("YTKIDS_ADB", "adb")
        self.serial = os.environ.get("YTKIDS_ADB_SERIAL", "127.0.0.1:6610")
        self.env = {**os.environ, **({"ANDROID_ADB_SERVER_PORT": os.environ["YTKIDS_ADB_PORT"]}
                                     if "YTKIDS_ADB_PORT" in os.environ else {})}

    def run(self, *args):
        return subprocess.run([self.adb, "-s", self.serial, *args], capture_output=True, text=True, env=self.env).stdout

    def screen(self):
        """The current screen as XML. The old dump is removed first, so a failed dump can't be mistaken for it."""
        for _ in range(3):
            self.run("shell", "rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml")
            xml = self.run("exec-out", "cat", "/sdcard/ui.xml")
            if xml.rstrip().endswith("</hierarchy>"):
                return xml
            time.sleep(1)
        raise WrongScreen("cannot read the screen")

    def tap(self, x, y, wait=2):
        self.run("shell", "input", "tap", str(x), str(y))
        time.sleep(wait)

    def scroll(self, xml, up=False):
        bottom = (find(xml, MODE) or [0, 800])[1]
        a, b = (int(bottom * 0.85), int(bottom * 0.3))[::-1 if up else 1]
        self.run("shell", "input", "swipe", "40", str(a), "40", str(b),
                 "120" if up else "500")  # left margin: no tile under it
        time.sleep(2)

    def browse(self):
        """Get back to the browse screen (leave a video or the search page), or stop."""
        for _ in range(6):
            xml = self.screen()
            if on_browse(xml):
                return xml
            home = find(xml, "Home") if find(xml, MODE) and not channel_title(xml) else None
            if home:
                self.tap((home[0] + home[2]) // 2, (home[1] + home[3]) // 2, 3)
            else:
                self.run("shell", "input", "keyevent", "KEYCODE_BACK")
                time.sleep(2)
        raise WrongScreen(f'not in "{MODE}" – the parent has to open it')

    def open_tab(self, tab):
        """Top of a tab. The app sometimes drops the tabs and shows one mixed list: then that list, pulled down
        once more, which loads a new batch."""
        xml = self.browse()
        for _ in range(40):  # logo and tabs scroll away with the list
            if find(xml, "YouTube Kids"):  # not the tab name: a collection tile can be called "Shows" too
                break
            self.scroll(xml, up=True)
            xml = self.browse()
        else:
            raise WrongScreen("cannot reach the top of the list")
        chip = find(xml, tab)
        if chip:
            self.tap((chip[0] + chip[2]) // 2, (chip[1] + chip[3]) // 2, 4)
        else:
            self.scroll(xml, up=True)
        return self.browse()

    def open_channel(self, spot):
        """From a tile to the list of its channel's videos (each with its own "+"). -> channel name.
        Player controls hide after a few seconds, so show them and look for the channel picture."""
        self.tap(*spot, 5)
        for _ in range(4):
            for n in ET.fromstring(self.screen()).iter("node"):
                if n.get("content-desc", "").endswith(TO_CHANNEL):
                    b = box(n)
                    self.tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, 4)
                    name = channel_title(self.screen())
                    if name:
                        return name
            self.tap(960, 450, 1)  # middle of the video
        raise WrongScreen("no way from this video to its channel")

    def channel(self, name):
        """The channel page of `name`, or stop."""
        xml = self.screen()
        if channel_title(xml) != name or not find(xml, MODE):
            raise WrongScreen(f"left the channel page of {name}")
        return xml

    def clean(self):
        self.run("shell", "rm", "-f", "/sdcard/ui.xml")


def key(title):
    """Match key of a title as the app shows it vs as the API returns it."""
    return re.sub(r"\W+", " ", html.unescape(title).lower()).strip()


def _api_uploads(c, limit):
    allowed = config.languages()
    for v in youtube.videos([u[0] for u in youtube.uploads(c["id"])[:limit]]):
        bad = not v["status"].get("madeForKids") or [f for f in video_flags(v, allowed) if f not in LONG_FLAGS]
        yield v["id"], v["snippet"]["title"], youtube.seconds(v["contentDetails"]["duration"]), not bad


def _ytdlp_uploads(c, limit):
    """Same without API quota, but title and length only: no made-for-kids mark, declared language or chapters."""
    allowed = config.languages()
    out = subprocess.run(["yt-dlp", "--flat-playlist", "-j", "--playlist-end", str(limit),
                          f'https://www.youtube.com/channel/{c["id"]}/videos'], capture_output=True, text=True).stdout
    for line in out.splitlines():
        j = json.loads(line)
        yield j["id"], j["title"], int(j.get("duration") or 0), not set(title_languages(j["title"])) - set(allowed)


def build_index(per_channel=1000, workers=4, log=print):
    """Vet videos on the web ahead of time, so the app only needs a lookup: uploads of every `ok` channel that
    pass the title screen, last 1–25 min and raise no flag. This only supplies ids; nothing is approvable until
    Claude has judged it (review_tiles, judge).
    Channels marked ok by numbers alone ("approval vet" notes) are not trusted enough and are left out.
    -> {key: [[seconds, video_id, channel], ...]} merged into <data>/approve_index.json."""
    index = config.load("approve_index.json", {})
    have = {name for hits in index.values() for _, _, name in hits}
    chans = [c for c in review.channels() if c["status"] == "ok" and c["name"] not in have
             and not c.get("note", "").startswith(("approval vet", "auto-vet"))]

    def one(c):
        try:
            rows, how = list(_api_uploads(c, per_channel)), "api"
        except urllib.error.HTTPError:  # 403: the daily API quota is used up
            rows, how = list(_ytdlp_uploads(c, per_channel)), "yt-dlp"
        keep = [(key(t), sec, vid, c["name"]) for vid, t, sec, ok in rows
                if ok and 60 <= sec <= MAX_MINUTES * 60 and not title_screen(t, f"{sec // 60}:{sec % 60:02d}")]
        log(f'{c["name"]}: {len(keep)} usable of {len(rows)} ({how})')
        return keep

    with ThreadPoolExecutor(workers) as pool:
        for keep in pool.map(one, chans):
            for k, sec, vid, name in keep:
                index.setdefault(k, []).append([sec, vid, name])
    config.save("approve_index.json", index)
    return index


def lookup(index, title, dur):
    """Index hit for a tile (same title start and length within 2 s) -> [sec, id, channel] or None."""
    for sec, vid, name in index.get(key(title), []):
        if abs(sec - minutes(dur) * 60) <= 2:
            return [sec, vid, name]


def resolve(title, dur):
    """Video id of a tile (the app shows no ids or channels): YouTube search, same title start and length."""
    q = re.sub(r"[^\w\s|@!'’?,.&:\-]", "", title)[:100]
    lines = subprocess.run(["yt-dlp", "--flat-playlist", "-j", f"ytsearch5:{q}"],
                           capture_output=True, text=True, timeout=90).stdout.splitlines()
    for j in map(json.loads, lines):
        if abs((j.get("duration") or 0) - minutes(dur) * 60) <= 2 and key(j["title"]) == key(title):
            return j["id"]


def inspect(title, dur, vid=None, blocked=(), allowed=("vi", "en")):
    """Look a tile up on YouTube and collect what is needed to judge its content: channel, description,
    captions, flags, and for survivors the storyboard. No API quota. -> dict; "reject" is the reason it failed
    a hard gate, else None. A survivor is NOT approved yet: Claude reads and looks, then calls judge()."""
    out = {"title": title, "dur": dur, "reject": title_screen(title, dur)}
    if out["reject"]:
        return out
    vid = vid or resolve(title, dur)
    if not vid:
        return out | {"reject": "not found on YouTube"}
    info = json.loads(subprocess.run(["yt-dlp", "-j", "--skip-download", "--no-warnings", "--", vid],
                                     capture_output=True, text=True, timeout=120).stdout or "{}")
    if not info:
        return out | {"id": vid, "reject": "no video data"}
    sec = int(info.get("duration") or 0)
    out |= {"id": vid, "channel": info.get("channel"), "channel_id": info.get("channel_id"),
            "description": (info.get("description") or "")[:500], "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"}
    if info.get("channel_id") in blocked:
        return out | {"reject": "blocked channel"}
    resource = {"contentDetails": {"duration": f"PT{sec}S"}, "status": {"madeForKids": True},  # shown in the Kids app
                "snippet": {"title": info["title"], "description": info.get("description"), "tags": info.get("tags"),
                            "defaultAudioLanguage": info.get("language")}}
    found = video_flags(resource, allowed)
    said, speech_flags = speech(vid, sec, allowed=allowed)
    out |= said | {"flags": found + speech_flags}
    hard = [f for f in out["flags"] if not (f in LONG_FLAGS and LEARN.search(title))]
    if hard:
        return out | {"reject": "flags " + ", ".join(f[:40] for f in hard)}
    return out | {"reject": None, "sheets": storyboard(info)}


def storyboard(info):
    """YouTube's own preview sheets (5×5 frames each) across the whole video: they show what captions cannot –
    fights, dark scenes, songs without speech. -> image files to Read, in order."""
    sheets = sorted((f for f in info.get("formats", []) if f["format_id"].startswith("sb") and f["width"] >= 150),
                    key=lambda f: f["width"])
    folder, out = config.run_dir() / "sheets", []
    folder.mkdir(exist_ok=True)
    for n, part in enumerate(sheets[0]["fragments"] if sheets else []):
        f = folder / f'{info["id"]}_{n}.webp'
        try:
            with urllib.request.urlopen(part["url"], timeout=30) as r:
                f.write_bytes(r.read())
        except OSError:  # Claude sees that the list is short or empty and leaves the video out
            break
        out.append(str(f))
    return out


def _remember(rows, verdict):
    """Keep the verdict for good: a blocked video is never approved later (rejected_ids)."""
    review.save_verdicts([{"id": r["id"], "channelId": r.get("channel_id"), "channel": r.get("channel"), "title": r["title"],
                           "verdict": verdict, "reason": review.APP + (r["reject"] or r.get("why", "judged by content"))} for r in rows])


def review_tiles(workers=4, log=print):
    """Second source: tiles the app showed that are not in the index. Inspect them on YouTube in parallel.
    -> survivors for Claude to judge, kept in runs/<date>/approve_review.json."""
    path, allowed = f"runs/{config.today()}/approve_review.json", config.languages()
    done = config.load(path, {})
    blocked = {c["id"] for c in review.channels() if c["status"] == "block"}
    bad = rejected_ids()
    pending = config.load(f"runs/{config.today()}/approve_cache.json", {}).get("pending", {})
    index = config.load("approve_index.json", {})

    def one(item):
        try:
            r = inspect(*item, vid=(lookup(index, *item) or [0, None])[1], blocked=blocked, allowed=allowed)
        except (subprocess.TimeoutExpired, ValueError) as e:
            r = {"title": item[0], "dur": item[1], "reject": f"error {type(e).__name__}"}
        return r | ({"reject": "judged bad before"} if r.get("id") in bad else {})

    with ThreadPoolExecutor(workers) as pool:
        for r in pool.map(one, [i for i in pending.items() if i[0] not in done]):
            done[r["title"]] = r
            config.save(path, done)
    _remember([r for r in done.values() if r["reject"] and r.get("id")], "block")
    left = [r for r in done.values() if not r["reject"] and "accepted" not in r]
    log(f"{len(done)} tiles inspected, {len(left)} to judge -> {path}")
    return left


def judge(verdicts):
    """Claude's verdicts on the survivors of review_tiles: [{id, verdict: "pass"|"block", reason}]. Every verdict
    needs its reason – the parent asks "why?" later. A pass becomes approvable; a video not listed stays open.
    -> {"pass": n, "block": n, "open": n}"""
    for v in verdicts:
        if v.get("verdict") not in ("pass", "block") or not v.get("reason", "").strip():
            raise ValueError(f'{v.get("id")}: needs verdict "pass" or "block" and a reason')
    path, by_id = f"runs/{config.today()}/approve_review.json", {v["id"]: v for v in verdicts}
    done, index = config.load(path, {}), config.load("approve_index.json", {})
    count = Counter()
    for r in done.values():
        if r["reject"] or "accepted" in r:
            continue
        v = by_id.get(r["id"])
        count[v["verdict"] if v else "open"] += 1
        if not v:
            continue
        r["accepted"], r["why"] = v["verdict"] == "pass", v["reason"].strip()
        _remember([r], v["verdict"])
        if r["accepted"]:
            index.setdefault(key(r["title"]), []).insert(0, [round(minutes(r["dur"]) * 60), r["id"], f'reviewed: {r["channel"]}'])
    config.save(path, done)
    config.save("approve_index.json", index)
    return {k: count[k] for k in ("pass", "block", "open")}


def approved_videos():
    """Every video our walks approved and did not withdraw since, on any day: [{id, title, dur, channel, date}].
    The id comes from the judged record of that day, else from the index (same title and length)."""
    index, last = config.load("approve_index.json", {}), {}
    for f in sorted((config.DATA / "runs").glob("*/approve_cache.json")):
        state = json.loads(f.read_text())
        for title, (ok, why) in state["tiles"].items():
            if ok or why.startswith("withdrawn"):
                last[title] = (ok, f.parent.name, state.get("dur", {}).get(title))
    out = []
    for title, (ok, date, dur) in last.items():
        if not ok:
            continue
        judged = config.load(f"runs/{date}/approve_review.json", {}).get(title, {})
        dur = dur or judged.get("dur")
        hits = index.get(key(title), [])
        hit = next((h for h in hits if dur and abs(h[0] - minutes(dur) * 60) <= 2), hits[0] if hits else None)
        out.append({"id": judged.get("id") or (hit and hit[1]), "title": title, "dur": dur, "date": date,
                    "channel": judged.get("channel") or (hit and hit[2].removeprefix("reviewed: "))})
    return out


def mark_withdraw(rows):
    """Approvals that are wrong after all ([{id, title, channel, reason}], any day): remember them as bad, so
    they are never approved again, and let the next walk (approve or recheck) withdraw them in the app."""
    path = f"runs/{config.today()}/approve_cache.json"
    state = config.load(path, {"tiles": {}, "approved": 0})
    for r in rows:
        state.setdefault("withdraw", {})[r["title"]] = r["reason"]
    config.save(path, state)
    review.save_verdicts([{"id": r["id"], "title": r["title"], "channel": r.get("channel"), "verdict": "block",
                           "reason": review.APP + r["reason"]} for r in rows if r.get("id")])


def undo(video_id, reason):
    """An approval turned out wrong: remember the video as bad and let the next walk withdraw it. -> its title"""
    hit = next((v for v in approved_videos() if v["id"] == video_id), None)
    if not hit:
        raise ValueError(f"{video_id} is not among our approvals")
    mark_withdraw([hit | {"reason": reason}])
    return hit["title"]


def reaudit(sheets=True, workers=4, log=print):
    """The criteria changed: apply them to every video approved before. A title that fails a rule now is
    withdrawn at once; the others come back with thumbnail and storyboard for Claude to look at again and
    answer with rejudge(). -> {"withdraw": [...], "rejudge": [...]}, kept in runs/<date>/reaudit.json"""
    bad, withdraw_now, again = rejected_ids(), [], []
    for v in approved_videos():
        if v["id"] in bad:
            continue  # already turned down, waiting for the walk
        cats = categories(v["title"])
        if cats or title_screen(v["title"], v["dur"] or "0:00"):
            withdraw_now.append(v | {"reason": "new criteria: " + (", ".join(cats) or "title")})
        else:
            again.append(v)

    def look(v):
        v = v | {"thumb": f'https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg'} if v["id"] else v
        if not (sheets and v["id"]):
            return v
        try:
            info = json.loads(subprocess.run(["yt-dlp", "-j", "--skip-download", "--no-warnings", "--", v["id"]],
                                             capture_output=True, text=True, timeout=120).stdout or "{}")
        except subprocess.TimeoutExpired:
            info = {}
        return v | ({"description": (info.get("description") or "")[:300], "sheets": storyboard(info)} if info else {})

    with ThreadPoolExecutor(workers) as pool:
        again = list(pool.map(look, again))
    mark_withdraw(withdraw_now)
    result = {"withdraw": withdraw_now, "rejudge": again}
    config.save(f"runs/{config.today()}/reaudit.json", result)
    log(f"{len(withdraw_now)} approvals fail the criteria now (withdrawn at the next walk), {len(again)} to look at again")
    return result


def rejudge(verdicts):
    """Claude's second look at the approvals listed by reaudit(): [{id, verdict: "pass"|"block", reason}].
    A block is withdrawn at the next walk; a pass stays approved. -> {"pass": n, "block": n}"""
    for v in verdicts:
        if v.get("verdict") not in ("pass", "block") or not v.get("reason", "").strip():
            raise ValueError(f'{v.get("id")}: needs verdict "pass" or "block" and a reason')
    listed = {v["id"]: v for v in config.load(f"runs/{config.today()}/reaudit.json", {"rejudge": []})["rejudge"]}
    unknown = [v["id"] for v in verdicts if v["id"] not in listed]
    if unknown:
        raise ValueError(f"not in today's reaudit list: {unknown}")
    mark_withdraw([listed[v["id"]] | {"reason": v["reason"].strip()} for v in verdicts if v["verdict"] == "block"])
    return {k: sum(v["verdict"] == k for v in verdicts) for k in ("pass", "block")}


def note_badges(xml, state):
    """What the app itself says about approvals: ours seen again ("confirmed"), ours that lost the badge
    ("lost"), and approved tiles that are not ours ("foreign": the parent, or a channel approved whole)."""
    for t in parse_tiles(xml):
        title, ours = t["title"], state["tiles"].get(t["title"], [False])[0]
        if ours and state.get("dur", {}).get(title, t["dur"]) != t["dur"]:  # another video under the same title
            title, ours = f'{title} ({t["dur"]})', False
        for name, true in (("confirmed", ours and t["approved"]), ("lost", ours and not t["approved"]),
                           ("foreign", t["approved"] and not ours and title not in state["earlier"])):
            group = state.setdefault(name, [])
            if true and title not in group:
                group.append(title)
            elif not true and title in group:
                group.remove(title)


def _load_state(path):
    state = config.load(path, {"tiles": {}, "approved": 0})
    state.setdefault("pending", {})
    # withdrawals not done on an earlier day carry over until the walk finds the tile
    todo = {}
    for f in sorted((config.DATA / "runs").glob("*/approve_cache.json")):
        old = state if f == config.DATA / path else json.loads(f.read_text())
        todo.update(old.get("withdraw", {}))
        for t, v in old["tiles"].items():
            if v[1].startswith("withdrawn"):
                todo.pop(t, None)
    if todo:
        state["withdraw"] = todo
    state["earlier"] = [t for f in (config.DATA / "runs").glob("*/approve_cache.json") if f.parent.name != config.today()
                        for t, v in json.loads(f.read_text())["tiles"].items() if v[0]]
    return state


def _reject_group(reason):
    """Hard-gate reason -> one of a few groups the parent's page can name."""
    if not reason.startswith("flags "):
        return reason.split(" ")[0] if reason.startswith("error") else reason
    flags = reason[6:].split(", ")
    for group, test in (("bad speech", "bad_speech"), ("no captions", "no_subtitles"), ("language", "lang_")):
        if any(f.startswith(test) for f in flags):
            return group
    return "long without chapters" if set(flags) <= LONG_FLAGS else "other flags"


def report():
    """Every approval run in the shape of the parent's review page, newest first, one record per day:
    {date, approved, confirmed, withdrawn, left_out: [{id, title, channel, minutes, reason}], auto: {group: n},
    foreign: [title]}. The CLI writes it to approvals.json, published next to the page's index.html."""
    index, days = config.load("approve_index.json", {}), []
    for f in sorted((config.DATA / "runs").glob("*/approve_cache.json"), reverse=True):
        state = json.loads(f.read_text())
        judged = config.load(f"runs/{f.parent.name}/approve_review.json", {})

        def row(title, reason=""):
            hit = next(iter(index.get(key(title), [])), [0, "", ""])
            r = judged.get(title, {})
            sec = minutes(r["dur"]) * 60 if "dur" in r else hit[0]
            return {"id": r.get("id") or hit[1], "title": title, "minutes": max(1, round(sec / 60)),
                    "channel": r.get("channel") or hit[2].removeprefix("reviewed: "), "reason": reason or r.get("why", "")}

        days.append({
            "date": f.parent.name,
            "approved": [row(t) for t, v in state["tiles"].items() if v[0]],
            "confirmed": len(state.get("confirmed", [])),
            "withdrawn": [row(t, v[1].removeprefix("withdrawn").removeprefix(": ")) for t, v in state["tiles"].items()
                          if v[1].startswith("withdrawn")],
            "left_out": [row(t) for t, r in judged.items() if r.get("accepted") is False],
            "auto": dict(Counter(_reject_group(r["reject"]) for r in judged.values() if r["reject"]).most_common()),
            "foreign": state.get("foreign", [])})
    return days


def rejected_ids():
    """Videos already judged bad one by one (blocked, waiting to be blocked, or a block verdict)."""
    out = {b["id"] for f in ("blocked.json", "backlog.json") for b in config.load(f, [])}
    for f in (config.DATA / "runs").glob("*/feed_verdicts.json"):
        out |= {v["id"] for v in json.loads(f.read_text()) if v["verdict"] == "block"}
    return out


def approvable():
    """Index entries Claude has judged (judge). A trusted channel is not enough: one "0% bad" channel also
    carried a fighting series whose titles and captions raised no flag."""
    bad = rejected_ids()
    return {k: good for k, hits in config.load("approve_index.json", {}).items()
            if (good := [h for h in hits if h[2].startswith("reviewed:") and h[1] not in bad])}


def withdraw(phone, read, state, log):
    """Undo our own approvals that a later check turned down (state["withdraw"]: {title: reason}) if they are on screen."""
    xml = read()
    for title in [t["title"] for t in parse_tiles(xml) if t["approved"] and t["title"] in state.get("withdraw", {})]:
        now = next((t for t in parse_tiles(xml) if t["title"] == title and t["approved"]), None)
        spot = tappable(now["bounds"], xml) if now else None
        if spot:
            phone.tap(*spot)
            xml = read()
            if any(t["title"] == title and not t["approved"] for t in parse_tiles(xml)):
                state["approved"] -= state["tiles"].get(title, [False])[0]  # approved today, else on an earlier day
                state["tiles"][title] = [False, "withdrawn: " + state["withdraw"].pop(title)]
                log(f"withdrawn: {title[:70]}")
    return xml


def press(phone, read, state, title, dur, why, log):
    """Press "+" on one tile and count it only if the app confirms. `read` returns the current screen or stops.
    Title and length must both match: a series can post several videos under one title.
    A covered or moved tile stays "not in index", so it is tried again after the next scroll. -> the screen"""
    xml = read()  # fresh positions right before the tap
    same = lambda u: (u["title"], u["dur"]) == (title, dur)
    now = next((u for u in parse_tiles(xml) if same(u) and not u["approved"]), None)
    spot = tappable(now["bounds"], xml) if now else None
    if not spot:
        return xml
    phone.tap(*spot)
    xml = read()
    done = any(same(u) and u["approved"] for u in parse_tiles(xml))
    state.setdefault("dur", {})[title] = dur
    state["tiles"][title] = [done, "approved, " + why if done else "tap not confirmed"]
    state["approved"] += done
    log(f'{state["approved"]} {"approved" if done else "NOT CONFIRMED"}: {title[:70]} ({why})')
    return xml


def run_channels(target=100, per_channel=8, scrolls=12, log=print):
    """When the tabs run dry (they hold ~300 videos): open the pages of trusted channels from their tiles. Judged
    videos get their own "+" pressed – never the channel's; up to `per_channel` others become "pending" for
    review_tiles(). So it takes two passes: collect, judge, then approve.
    target 0 only re-checks: it opens the channels of our approvals not seen again yet and presses no "+"."""
    phone, path = Phone(), f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state = _load_state(path)
    visited, trusted = set(state.get("channels_done", [])), config.load("approve_index.json", {})
    judged = config.load(f"runs/{config.today()}/approve_review.json", {})
    bad, ready = rejected_ids(), approvable()
    back = {key(t) for t in state.get("withdraw", {})}
    waiting_back = {h[2].removeprefix("reviewed: ") for k in back for h in trusted.get(k, [])}
    approved = {key(t) for t, v in state["tiles"].items() if v[0]}
    waiting = {h[2].removeprefix("reviewed: ") for k, hits in ready.items() if k not in approved for h in hits} | waiting_back
    if not target:
        unseen = {key(t) for t, v in state["tiles"].items() if v[0] and t not in state.get("confirmed", [])}
        waiting = {h[2].removeprefix("reviewed: ") for k in unseen for h in trusted.get(k, [])} | waiting_back
    opened = set()

    def walk(name):
        xml, noted = phone.channel(name), 0
        for _ in range(scrolls):
            xml = withdraw(phone, lambda: phone.channel(name), state, log)
            note_badges(xml, state)
            for t in parse_tiles(xml):
                title = t["title"]
                if t["approved"] or state["tiles"].get(title, [0, "not in index"])[1] != "not in index":
                    continue
                if target and lookup(ready, title, t["dur"]):
                    xml = press(phone, lambda: phone.channel(name), state, title, t["dur"], "channel page: " + name, log)
                    if state["approved"] >= target:
                        return
                elif noted < per_channel and title not in judged and title not in state["pending"]:
                    hit = lookup(trusted, title, t["dur"])
                    if not title_screen(title, t["dur"]) and not (hit and hit[1] in bad):
                        state["pending"][title] = t["dur"]
                        noted += 1
            config.save(path, state)
            seen = {t["title"] for t in parse_tiles(xml)}
            phone.scroll(xml)
            xml = phone.channel(name)
            if {t["title"] for t in parse_tiles(xml)} == seen:
                break
        log(f"   {noted} to judge")

    def next_tile(xml):
        for t in parse_tiles(xml):
            hit, spot = lookup(trusted, t["title"], t["dur"]), tappable(t["at"], xml)
            name = hit and hit[2].removeprefix("reviewed: ")
            if hit and spot and name not in opened and (name in waiting or target and name not in visited):
                return name, spot

    try:
        for tab in TABS:
            xml = phone.open_tab(tab)
            for _ in range(40):
                while found := next_tile(xml):
                    opened.add(found[0])
                    visited.add(found[0])
                    state["channels_done"] = sorted(visited)
                    try:
                        name = phone.open_channel(found[1])
                        log(f"-- channel {name}")
                        walk(name)
                    except WrongScreen as e:
                        log(f"-- {found[0]}: {e}")
                    config.save(path, state)
                    if target and state["approved"] >= target:
                        return state
                    xml = phone.browse()
                seen = {t["title"] for t in parse_tiles(xml)}
                phone.scroll(xml)
                xml = phone.browse()
                if {t["title"] for t in parse_tiles(xml)} == seen:
                    break
    finally:
        config.save(path, state)
        phone.clean()
    return state


def run(target=100, rounds=3, scrolls=40, log=print):
    """Walk the tabs and approve every tile Claude has judged good (judge) until `target` are
    approved. Other tiles are noted as "pending" for review_tiles(). An approval counts only after the app
    shows "Video Approved" on that tile. target 0 only re-checks the badges and presses no "+"."""
    phone = Phone()
    path = f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state = _load_state(path)
    try:
        for _ in range(rounds):
            for tab in TABS:
                xml = phone.open_tab(tab)
                for _ in range(scrolls):
                    xml = withdraw(phone, phone.browse, state, log)
                    note_badges(xml, state)
                    index = approvable()  # re-read: review_tiles/judge add to it while we walk
                    for t in parse_tiles(xml):
                        title = t["title"]
                        if t["approved"] or state["tiles"].get(title, [False, "not in index"])[1] != "not in index":
                            continue  # misses are looked up again: the index grows between runs
                        hit = lookup(index, title, t["dur"])
                        state["tiles"][title] = [False, "not in index"]
                        if not hit:
                            state["pending"][title] = t["dur"]
                            continue
                        if not target:
                            continue
                        why = "indexed " + hit[2]
                        xml = press(phone, phone.browse, state, title, t["dur"], why, log)
                        if state["approved"] >= target:
                            return state
                    config.save(path, state)
                    before = {t["title"] for t in parse_tiles(xml)}
                    phone.scroll(xml)
                    xml = phone.browse()
                    if {t["title"] for t in parse_tiles(xml)} == before:
                        break  # end of the list
                log(f'{tab}: {len(state["tiles"])} tiles seen, {state["approved"]} approved')
    finally:
        config.save(path, state)
        phone.clean()
    return state
