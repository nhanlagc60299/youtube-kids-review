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
import xml.etree.ElementTree as ET

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import config, review, seasons, youtube
from .language import title_languages
from .rules import categories, flags as video_flags, is_bad
from .transcript import Unavailable, fetch, speech, video_info, ytdlp

MAX_MINUTES = 25
# Not approved from the browse tabs: seasonal/horror words, toy/prank/clickbait formats, hashtags, music videos.
SKIP = re.compile(r"ghost|halloween|monster|zombie|candy|surprise|fifa|highlights|lunar|santa|christmas|trailer|"
                  r"vevo|official video|\bmv\b|challenge|unbox|\btoys?\b|review|slime|prank|spider|witch|dragon|"
                  r"battle|fight|\bshorts?\b|#", re.I)
LEARN = re.compile(r"numberblocks|alphablocks|abc|learn|count|phonics|chữ|số|dạy|học|alphabet|colors?|shapes?", re.I)
LONG_FLAGS = {"over_20_min", "long_no_chapters"}
TABS = ("Shows", "Music", "Learning", "Explore")  # not "All"/"Collections": their "+" approves whole collections
MODE = "Parent approval mode"
PREVIEW = "Parent preview mode"  # menu > Preview: exactly what the child sees, every tile with its badge
MENU = "Approve content menu"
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
                and text not in ("Home", "Search", "Your stuff", "Profile", MODE, PREVIEW):
            cur["title"], cur["at"] = text, box(n)
    return [t for t in out if "title" in t]


def title_screen(title, dur):
    """Cheap pre-check before any network call. -> reason it fails, or None."""
    if minutes(dur) > MAX_MINUTES:
        return "longer than 25 minutes"
    if seasons.ALWAYS_SKIP.search(title):
        return "title"
    words = seasons.let_through(title)  # a holiday's own words pass in its season; every other word still counts
    if SKIP.search(words) or categories(words) or is_bad(words):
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


def banner(xml_text):
    """Bounds of the black bar that covers the list in both parent modes, or None on the child's own screens."""
    return find(xml_text, MODE) or find(xml_text, PREVIEW)


def selected(xml_text, tab):
    """Is this tab the chosen one? Tapping it again would unselect it and go back to "All"."""
    return any(n.get("text") == tab and n.get("selected") == "true" for n in ET.fromstring(xml_text).iter("node"))


def on_browse(xml_text):
    """Browsing in approval mode: the mode banner and the selected Home button. A playing video or the search
    page lacks one of them."""
    home = [n for n in ET.fromstring(xml_text).iter("node") if n.get("content-desc") == "Home"]
    return (bool(find(xml_text, MODE)) and bool(home) and home[0].get("selected") == "true"
            and channel_title(xml_text) is None)  # a channel page keeps Home selected too


def left_mode(xml_text, windows=""):
    """The app has dropped approval mode: the child's list, or its profile settings (seen 13/12/2026)."""
    focus = [line for line in windows.splitlines() if "mCurrentFocus" in line]
    return bool(find(xml_text, "Approved for you")) or "ProfileSettingsActivity" in "".join(focus)


def backable(xml_text):
    """Screens Back safely leaves for the list: a playing video, the search page, a channel page."""
    return any(find(xml_text, label) for label in ("Clear query", "Search YouTube Kids")) or any(
        n.get("content-desc", "").endswith(TO_CHANNEL) or n.get("resource-id", "").endswith("/watch_player")
        for n in ET.fromstring(xml_text).iter("node")) or bool(
        channel_title(xml_text))


def channel_title(xml_text):
    """Name on a channel page, None on any other screen."""
    root = ET.fromstring(xml_text)
    tiles = {id(c) for f in root.iter("node") if f.get("resource-id", "").endswith("/tile_footer")
             for c in f}  # a channel tile in the browse list carries a channel_title too (13/12/2026)
    return next((n.get("text") for n in root.iter("node")
                 if n.get("resource-id", "").endswith("/channel_title") and id(n) not in tiles), None)


def tappable(bounds, xml_text):
    """Centre of a "+" that nothing covers: above the mode banner and clear of the floating menu button."""
    x, y = (bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2
    bar, menu = banner(xml_text), find(xml_text, MENU)
    if not bar or y >= bar[1] - 10 or y < 10:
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
        if "dump" not in str(args) and args[:1] != ("exec-out",):  # every input, for when the app leaves its mode
            with open(config.run_dir() / "adb.log", "a") as f:
                f.write(f"{time.strftime('%H:%M:%S')} {' '.join(args)}\n")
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
        bottom = (banner(xml) or [0, 800])[1]
        a, b = (int(bottom * 0.85), int(bottom * 0.3))[::-1 if up else 1]
        self.run("shell", "input", "swipe", "40", str(a), "40", str(b),
                 "120" if up else "500")  # left margin: no tile under it
        # no pause: the next dump waits until the list stands still (20 of 20 reads, 10/12/2026)

    def browse(self):
        """Get back to the browse screen (leave a video or the search page), or stop."""
        for _ in range(6):
            xml = self.screen()
            if on_browse(xml):
                return xml
            if left_mode(xml, self.run("shell", "dumpsys", "window", "displays")):
                break  # Back from the child's list or the profile settings only leaves the app (13/12/2026)
            home = find(xml, "Home") if find(xml, MODE) and not channel_title(xml) else None
            if home:
                self.tap((home[0] + home[2]) // 2, (home[1] + home[3]) // 2, 3)
            elif backable(xml):
                (config.run_dir() / "before_back.xml").write_text(xml)  # the last screen Back was pressed on
                self.run("shell", "input", "keyevent", "KEYCODE_BACK")
                time.sleep(2)
            else:  # Back from the browse list itself opens the profile settings and ends approval mode (13/12/2026)
                (config.run_dir() / f"unknown_{time.strftime('%H%M%S')}.xml").write_text(xml)
                raise WrongScreen("unknown screen, saved for a look – nothing pressed")
        raise WrongScreen(f'not in "{MODE}" – the parent has to open it')

    def menu(self, item):
        """Pick "Preview" or "Add more" in the approval menu (never "Done": it ends the parent's session). -> screen"""
        for label in (MENU, item):
            b = find(self.screen(), label)
            if not b:
                raise WrongScreen(f'no "{label}" – the parent has to open "{MODE}"')
            self.tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, 3 if label == MENU else 8)
        xml = self.screen()
        if ok := find(xml, "Got it"):  # a notice on the first preview
            self.tap((ok[0] + ok[2]) // 2, (ok[1] + ok[3]) // 2, 3)
            xml = self.screen()
        return xml

    def preview(self):
        """The preview list now open, or stop."""
        xml = self.screen()
        if not find(xml, PREVIEW):
            raise WrongScreen("left the preview")
        return xml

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
        if not chip and find(xml, "Approved for you"):  # it fell back to the child's list, without any "+"
            self.menu("Preview")
            xml = self.menu("Add more")
            chip = find(xml, tab)
        if not chip:
            self.scroll(xml, up=True)
            return self.browse()
        for _ in range(3):  # a tap can get lost while the list is still settling
            if selected(xml, tab):
                return xml
            self.tap((chip[0] + chip[2]) // 2, (chip[1] + chip[3]) // 2, 4)
            xml = self.browse()
            chip = find(xml, tab) or chip
        raise WrongScreen(f"tab {tab} did not open")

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
        yield v["id"], v["snippet"]["title"], youtube.seconds(v["contentDetails"].get("duration", "P0D")), not bad


def _ytdlp_uploads(c, limit):
    """Same without API quota, but title and length only: no made-for-kids mark, declared language or chapters."""
    allowed = config.languages()
    out = subprocess.run(["yt-dlp", "--flat-playlist", "-j", "--playlist-end", str(limit),
                          f'https://www.youtube.com/channel/{c["id"]}/videos'], capture_output=True, text=True).stdout
    for line in out.splitlines():
        j = json.loads(line)
        yield j["id"], j["title"], int(j.get("duration") or 0), not set(title_languages(j["title"])) - set(allowed)


def _trusted():
    """`ok` channels, without those marked ok by numbers alone ("approval vet" notes)."""
    return [c for c in review.channels() if c["status"] == "ok"
            and not c.get("note", "").startswith(("approval vet", "auto-vet"))]


def build_index(per_channel=1000, workers=4, log=print):
    """Vet videos on the web ahead of time, so the app only needs a lookup: uploads of every `ok` channel that
    pass the title screen, last 1–25 min and raise no flag. This only supplies ids; nothing is approvable until
    Claude has judged it (review_tiles, judge).
    -> {key: [[seconds, video_id, channel], ...]} merged into <data>/approve_index.json."""
    index = config.load("approve_index.json", {})
    have = {name for hits in index.values() for _, _, name in hits}
    chans = [c for c in _trusted() if c["name"] not in have]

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


def lookup(index, title, dur, channel=None):
    """Index hit for a tile (same title, length within 2 s, and channel when the app shows it: on a channel
    page) -> [sec, id, channel] or None."""
    for sec, vid, name in index.get(key(title), []):
        if abs(sec - minutes(dur) * 60) <= 2 and (not channel or key(name.removeprefix("reviewed: ")) == key(channel)):
            return [sec, vid, name]


def resolve(title, dur):
    """Video id of a tile (the app shows no ids or channels): YouTube search, same title start and length."""
    q = re.sub(r"[^\w\s|@!'’?,.&:\-]", "", title)[:100]
    for j in ytdlp("--flat-playlist", f"ytsearch5:{q}", timeout=90):
        if abs((j.get("duration") or 0) - minutes(dur) * 60) <= 2 and key(j["title"]) == key(title):
            return j["id"]


def inspect(title, dur, vid=None, blocked=(), allowed=("vi", "en"), bad=(), trusted=()):
    """Look a tile up on YouTube and collect what is needed to judge its content: channel, description,
    captions, flags, and for survivors the storyboard. No API quota. -> dict; "reject" is the reason it failed
    a hard gate, else None. A survivor is NOT approved yet: Claude reads and looks, then calls judge().
    blocked/trusted: channel ids; bad: video ids judged bad before. Raises Unavailable when YouTube fails."""
    out = {"title": title, "dur": dur, "reject": title_screen(title, dur)}
    if out["reject"]:
        return out
    vid = vid or resolve(title, dur)
    if not vid:
        return out | {"reject": "not found on YouTube"}
    if vid in bad:
        return out | {"id": vid, "reject": "judged bad before"}
    info = video_info(vid)
    sec = int(info.get("duration") or 0)
    out |= {"id": vid, "channel": info.get("channel"), "channel_id": info.get("channel_id"),
            "description": (info.get("description") or "")[:500], "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"}
    if info.get("channel_id") in blocked:
        return out | {"reject": "blocked channel"}
    resource = {"contentDetails": {"duration": f"PT{sec}S"}, "status": {"madeForKids": True},  # shown in the Kids app
                "snippet": {"title": info["title"], "description": info.get("description"), "tags": info.get("tags"),
                            "defaultAudioLanguage": info.get("language")}}
    found = video_flags(resource, allowed)
    said, speech_flags = speech(vid, sec, info.get("channel_id") in trusted, allowed, info)
    if "lang_unknown:caption_error" in speech_flags:
        raise Unavailable("captions")
    out |= said | {"flags": found + speech_flags}
    fine = {"lang_from_channel"} | (LONG_FLAGS if LEARN.search(title) else set())
    if "lang_from_channel" in speech_flags:  # a song of a trusted channel: the pictures decide
        fine.add("no_subtitles")
    hard = [f for f in out["flags"] if f not in fine]
    if hard:
        return out | {"reject": "flags " + ", ".join(f[:40] for f in hard)}
    sheets = storyboard(info)
    return out | {"reject": None if sheets else "no storyboard", "sheets": sheets}


def storyboard(info):
    """YouTube's own preview sheets (5×5 frames each) across the whole video: they show what captions cannot –
    fights, dark scenes, songs without speech. -> image files to Read, in order."""
    sheets = sorted((f for f in info.get("formats", []) if f["format_id"].startswith("sb") and f["width"] >= 150),
                    key=lambda f: f["width"])
    folder, out = config.run_dir() / "sheets", []
    folder.mkdir(exist_ok=True)
    for n, part in enumerate(sheets[0]["fragments"] if sheets else []):
        f = folder / f'{info["id"]}_{n}.webp'
        f.write_bytes(fetch(part["url"]))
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
    trusted, bad = {c["id"] for c in _trusted()}, rejected_ids()
    pending = config.load(f"runs/{config.today()}/approve_cache.json", {}).get("pending", {})
    index = config.load("approve_index.json", {})

    def one(item):
        try:
            return inspect(*item, (lookup(index, *item) or [0, None])[1], blocked, allowed, bad, trusted)
        except (Unavailable, ValueError) as e:  # inspected again next time
            return {"title": item[0], "dur": item[1], "reject": f"error {type(e).__name__}: {e}"}

    with ThreadPoolExecutor(workers) as pool:
        for r in pool.map(one, [i for i in pending.items()
                                if (done.get(i[0], {}).get("reject") or "error" * (i[0] not in done)).startswith("error")]):
            done[r["title"]] = r
            config.save(path, done)
    _remember([r for r in done.values() if r["reject"] and r.get("id") and r["reject"] != "judged bad before"], "block")
    left = [r for r in done.values() if not r["reject"] and "accepted" not in r]
    log(f"{len(done)} tiles inspected, {len(left)} to judge -> {path}")
    return left


def judge(verdicts):
    """Claude's verdicts on the survivors of review_tiles: [{id, verdict: "pass"|"block", reason, season?}]. Every
    verdict needs its reason – the parent asks "why?" later. A pass becomes approvable; a video not listed stays
    open. `season` (an id of seasons.SEASONS, open now): the video is about that holiday and goes on the seasonal
    list, withdrawn when the season ends. -> {"pass": n, "block": n, "open": n}"""
    for v in verdicts:
        if v.get("verdict") not in ("pass", "block") or not v.get("reason", "").strip():
            raise ValueError(f'{v.get("id")}: needs verdict "pass" or "block" and a reason')
        if v.get("season") and v["season"] not in seasons.active():
            raise ValueError(f'{v.get("id")}: season {v["season"]} is not open now ({seasons.active()})')
    path, by_id = f"runs/{config.today()}/approve_review.json", {v["id"]: v for v in verdicts}
    done, index = config.load(path, {}), config.load("approve_index.json", {})
    count, still = Counter(), [r for r in done.values() if not r["reject"] and "accepted" not in r]
    for r in still:
        if by_id.get(r["id"], {}).get("verdict") == "pass" and not r.get("sheets"):
            raise ValueError(f'{r["id"]}: no pictures of the video, so it cannot pass')
    for r in still:
        v = by_id.get(r["id"])
        count[v["verdict"] if v else "open"] += 1
        if not v:
            continue
        r["accepted"], r["why"] = v["verdict"] == "pass", v["reason"].strip()
        if v.get("season"):
            r["season"] = v["season"]
        _remember([r], v["verdict"])
        if r["accepted"]:
            index.setdefault(key(r["title"]), []).insert(0, [round(minutes(r["dur"]) * 60), r["id"], f'reviewed: {r["channel"]}'])
    config.save(path, done)
    config.save("approve_index.json", index)
    return {k: count[k] for k in ("pass", "block", "open")}


def _runs():
    """Every approval walk so far, oldest first: [(date, state)]."""
    return [(f.parent.name, json.loads(f.read_text())) for f in sorted((config.DATA / "runs").glob("*/approve_cache.json"))]


def approved_videos():
    """Every video our walks approved and did not withdraw since, on any day: [{id, title, dur, channel, date}].
    The id comes from the judged record of that day, else from the index (same title and length)."""
    index, last = config.load("approve_index.json", {}), {}
    for date, state in _runs():
        for title, (ok, why) in state["tiles"].items():
            if ok or why.startswith("withdrawn"):
                last[title] = (ok, date, state.get("dur", {}).get(title))
    out = []
    for title, (ok, date, dur) in last.items():
        if not ok:
            continue
        judged = config.load(f"runs/{date}/approve_review.json", {}).get(title, {})
        dur = dur or judged.get("dur")
        hits = index.get(key(title), [])
        hit = next((h for h in hits if dur and abs(h[0] - minutes(dur) * 60) <= 2), hits[0] if hits else None)
        out.append({"id": judged.get("id") or (hit and hit[1]), "title": title, "dur": dur, "date": date,
                    "channel": judged.get("channel") or (hit and hit[2].removeprefix("reviewed: ")),
                    "season": judged.get("season")})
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
    waiting = _load_state(f"runs/{config.today()}/approve_cache.json")["withdraw"]
    for v in approved_videos():
        if v["title"] in waiting:
            continue  # already marked, the next walk withdraws it
        cats = categories(v["title"])
        if cats or title_screen(v["title"], v["dur"] or "0:00"):
            withdraw_now.append(v | {"reason": "new criteria: " + (", ".join(cats) or "title")})
        elif v["id"] in bad:  # turned down elsewhere (home feed, blocked on the web): the app still shows it
            withdraw_now.append(v | {"reason": "turned down in another scan"})
        else:
            again.append(v)

    def look(v):
        v = v | {"thumb": f'https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg'} if v["id"] else v
        if not (sheets and v["id"]):
            return v
        try:
            info = video_info(v["id"])
            return v | {"description": (info.get("description") or "")[:300], "sheets": storyboard(info)}
        except (Unavailable, OSError):
            return v  # no sheets: rejudge refuses a pass, run reaudit again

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
    blind = [v["id"] for v in verdicts if v["verdict"] == "pass" and not listed[v["id"]].get("sheets")]
    if blind:
        raise ValueError(f"no pictures to judge, cannot pass: {blind}")
    mark_withdraw([listed[v["id"]] | {"reason": v["reason"].strip()} for v in verdicts if v["verdict"] == "block"])
    return {k: sum(v["verdict"] == k for v in verdicts) for k in ("pass", "block")}


def note_badges(xml, state):
    """What the app itself says about approvals: ours seen again ("confirmed"), ours that lost the badge
    ("lost"), and approved tiles that are not ours ("foreign": the parent, or a channel approved whole).
    A channel page can list a video twice and mark only one of them, so a badge once seen wins for the day."""
    for t in parse_tiles(xml):
        title, earlier = t["title"], state["earlier"]
        ours = state["tiles"].get(title, [False])[0] or title in earlier
        if ours and (state.get("dur", {}).get(title) or earlier.get(title) or t["dur"]) != t["dur"]:  # another video, same title
            title, ours = f'{title} ({t["dur"]})', False
        seen = t["approved"] or title in state.get("confirmed", [])
        for name, true in (("confirmed", ours and seen), ("lost", ours and not seen),
                           ("foreign", t["approved"] and not ours)):
            group = state.setdefault(name, [])
            if true and title not in group:
                group.append(title)
            elif not true and title in group:
                group.remove(title)


def _load_state(path):
    state = config.load(path, {"tiles": {}, "approved": 0})
    state.setdefault("pending", {})
    state["earlier"] = {}  # {title: length} approved on another day and not withdrawn since
    todo = {}  # withdrawals not done on an earlier day carry over until the walk finds the tile
    for date, run in _runs():
        todo.update(run.get("withdraw", {}))
        for t, v in run["tiles"].items():
            if v[1].startswith("withdrawn"):
                state["earlier"].pop(t, None)
                todo.pop(t, None)
            elif v[0] and date != config.today():
                state["earlier"][t] = run.get("dur", {}).get(t)
    state["withdraw"] = todo | off_season()
    return state


def seasonal():
    """Videos judged good for a season (judge with "season"), any day: {id: season}"""
    out = {}
    for f in sorted((config.DATA / "runs").glob("*/approve_review.json")):
        out |= {r["id"]: r["season"] for r in json.loads(f.read_text()).values() if r.get("season") and r.get("id")}
    return out


def out_of_season(today=None):
    """Ids of seasonal videos whose season is closed or turned off: not approved now. -> set"""
    return {i for i, s in seasonal().items() if not seasons.in_season(s, today)}


def off_season():
    """Approvals of the seasonal list whose season is over: {title: reason} to withdraw. They stay judged good."""
    over = out_of_season()
    return {v["title"]: f'off season ({v["season"]})' for v in approved_videos() if v["id"] in over}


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
    index, days, gone = config.load("approve_index.json", {}), [], set()
    again = set()  # seen again on that day or a later one
    for date, state in reversed(_runs()):
        again |= set(state.get("confirmed", []))
        judged = config.load(f"runs/{date}/approve_review.json", {})

        def row(title, reason=""):
            hit = next(iter(index.get(key(title), [])), [0, "", ""])
            r = judged.get(title, {})
            sec = minutes(r["dur"]) * 60 if "dur" in r else hit[0]
            return {"id": r.get("id") or hit[1], "title": title, "minutes": max(1, round(sec / 60)),
                    "channel": r.get("channel") or hit[2].removeprefix("reviewed: "), "reason": reason or r.get("why", "")}

        days.append({
            "date": date,
            "approved": [row(t) for t, v in state["tiles"].items() if v[0] and t not in gone],
            "confirmed": sum(v[0] and t in again - gone for t, v in state["tiles"].items()),
            "withdrawn": [row(t, v[1].removeprefix("withdrawn").removeprefix(": ")) for t, v in state["tiles"].items()
                          if v[1].startswith("withdrawn")],
            "left_out": [row(t) for t, r in judged.items() if r.get("accepted") is False],
            "auto": dict(Counter(_reject_group(r["reject"]) for r in judged.values() if r["reject"]).most_common()),
            "foreign": state.get("foreign", [])})
        gone |= {t for t, v in state["tiles"].items() if v[1].startswith("withdrawn")}  # withdrawn on a later day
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
    bad = rejected_ids() | out_of_season()
    return {k: good for k, hits in config.load("approve_index.json", {}).items()
            if (good := [h for h in hits if h[2].startswith("reviewed:") and h[1] not in bad])}


def seasonal_candidates(sid, per_channel=500, workers=4, log=print):
    """Look for videos about an open season on the trusted channels (yt-dlp, no API quota): titles about it that
    pass the title screen become tiles to inspect (review_tiles), then to judge with "season": sid.
    -> how many were added"""
    if sid not in seasons.active():
        raise ValueError(f"{sid} is not open now; open: {seasons.active()}")
    about, index, bad = seasons.topic(sid), config.load("approve_index.json", {}), rejected_ids()
    path = f"runs/{config.today()}/approve_cache.json"

    def one(c):
        rows = [(vid, t, sec) for vid, t, sec, ok in _ytdlp_uploads(c, per_channel)
                if ok and about.search(t) and 60 <= sec <= MAX_MINUTES * 60 and vid not in bad
                and not title_screen(t, f"{sec // 60}:{sec % 60:02d}")]
        log(f'{c["name"]}: {len(rows)} about {sid}')
        return c["name"], rows

    with ThreadPoolExecutor(workers) as pool:
        found = list(pool.map(one, _trusted()))
    state, added = config.load(path, {"tiles": {}, "approved": 0}), 0
    for name, rows in found:
        for vid, t, sec in rows:
            if not any(h[1] == vid for h in index.get(key(t), [])):
                index.setdefault(key(t), []).append([sec, vid, name])
            dur = f"{sec // 60}:{sec % 60:02d}"
            if t not in state.setdefault("pending", {}):
                state["pending"][t], added = dur, added + 1
    config.save("approve_index.json", index)
    config.save(path, state)
    return added


def withdraw(phone, read, state, log, xml=None):
    """Undo our own approvals that a later check turned down (state["withdraw"]: {title: reason}) if they are on screen."""
    xml = xml or read()
    for title in [t["title"] for t in parse_tiles(xml) if t["approved"] and t["title"] in state.get("withdraw", {})]:
        now = next((t for t in parse_tiles(xml) if t["title"] == title and t["approved"]), None)
        spot = tappable(now["bounds"], xml) if now else None
        if spot:
            phone.tap(*spot)
            xml = read()
            if any(t["title"] == title and not t["approved"] for t in parse_tiles(xml)):
                state["approved"] -= state["tiles"].get(title, [False])[0]  # an earlier day's is not in today's count
                state["tiles"][title] = [False, "withdrawn: " + state["withdraw"].pop(title)]
                state["earlier"].pop(title, None)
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


def wanted(state, target):
    """What a walk still has to find: {channel: {title key}}. Judged videos not approved yet (target 0: approvals
    not seen again yet), and approvals to withdraw. `absent`: their channel page was walked and did not show them."""
    index, ready = config.load("approve_index.json", {}), approvable()
    if target:
        tried = {key(t) for t, v in state["tiles"].items() if v[1] != "not in index"}
        keys = set(ready) - tried - set(state.get("absent", []))
    else:
        ours = {t for t, v in state["tiles"].items() if v[0]} | set(state["earlier"])
        keys = {key(t) for t in ours - set(state.get("confirmed", []))}
    out = {}
    for k in keys | {key(t) for t in state.get("withdraw", {})}:
        for _, _, name in ready.get(k) or index.get(k, []):
            out.setdefault(name.removeprefix("reviewed: "), set()).add(k)
    return out


def run(target=100, per_channel=8, scrolls=12, log=print):
    """Walk the tabs and approve every tile Claude has judged good (judge) until `target` are approved. The tabs
    hold only ~300 videos, so on the way open the pages of trusted channels: judged videos get their own "+"
    pressed – never the channel's. Other tiles (up to `per_channel` a channel) become "pending" for review_tiles(),
    so it takes two passes: collect, judge, then approve. An approval counts only after the app shows "Video
    Approved" on that tile. target 0 only re-checks: it opens the channels of approvals not seen again yet and
    presses no "+"."""
    phone, path = Phone(), f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state = _load_state(path)
    index = config.load("approve_index.json", {})
    visited, opened, bad = set(state.get("channels_done", [])), set(), rejected_ids()
    full = lambda: target and state["approved"] >= target

    def tiles(xml, read, channel=None, room=1000):
        """Handle the tiles on screen. -> (screen, how many were noted as pending)"""
        xml, noted = withdraw(phone, read, state, log, xml), 0
        note_badges(xml, state)
        judged, ready = config.load(f"runs/{config.today()}/approve_review.json", {}), approvable()  # both grow meanwhile
        for t in parse_tiles(xml):
            title, dur = t["title"], t["dur"]
            if t["approved"] or state["tiles"].get(title, [False, "not in index"])[1] != "not in index":
                continue
            hit = lookup(ready, title, dur, channel)
            if hit and target:
                xml = press(phone, read, state, title, dur, "indexed " + hit[2], log)
                if full():
                    break
            elif not hit:
                known = lookup(index, title, dur, channel)
                state["tiles"][title] = [False, "not in index"]
                if noted < room and title not in judged and title not in state["pending"] \
                        and not (channel and title_screen(title, dur)) and not (known and known[1] in bad):
                    state["pending"][title] = dur
                    noted += 1
        return xml, noted

    def scroll(xml, read):
        """-> the next screen, or None at the end of the list"""
        config.save(path, state)
        seen = {t["title"] for t in parse_tiles(xml)}
        for _ in range(2):
            phone.scroll(xml)
            xml = read()
            if {t["title"] for t in parse_tiles(xml)} != seen:
                return xml
            time.sleep(3)  # the same tiles again: the end, or the next batch is still loading

    def walk(name, shown):
        """The channel page now open. `name` is the channel in the index, `shown` its name in the app."""
        read, noted = lambda: phone.channel(shown), 0
        xml = read()
        for _ in range(scrolls):
            xml, n = tiles(xml, read, name if key(name) == key(shown) else shown, per_channel - noted)
            noted += n
            if full() or noted >= per_channel and not wanted(state, target).get(name):
                break
            if not (xml := scroll(xml, read)):
                break
        if target:
            state["absent"] = sorted({*state.get("absent", []), *wanted(state, target).get(name, ())})
        log(f"   {noted} to judge")

    def next_tile(xml):
        want = wanted(state, target)
        for t in parse_tiles(xml):
            hit, spot = lookup(index, t["title"], t["dur"]), tappable(t["at"], xml)
            name = hit and hit[2].removeprefix("reviewed: ")
            if hit and spot and name not in opened and (name in want or target and name not in visited):
                return name, spot

    try:
        for tab in TABS:
            xml = phone.open_tab(tab)
            for _ in range(40):
                xml, _ = tiles(xml, phone.browse)
                while not full() and (found := next_tile(xml)):
                    opened.add(found[0])
                    visited.add(found[0])
                    state["channels_done"] = sorted(visited)
                    try:
                        shown = phone.open_channel(found[1])
                        log(f"-- channel {shown}")
                        walk(found[0], shown)
                    except WrongScreen as e:
                        log(f"-- {found[0]}: {e}")
                    xml = phone.browse()
                if full():
                    return state
                if not (xml := scroll(xml, phone.browse)):
                    break
            log(f'{tab}: {len(state["tiles"])} tiles seen, {state["approved"]} approved')
    finally:
        config.save(path, state)
        phone.clean()
    return state


def check_preview(log=print):
    """The quick re-check: go through the app's preview (what the child can watch now), note our approvals there and
    withdraw the ones turned down. The list can miss a few approvals, so absent is not proof of gone. -> state"""
    phone, path = Phone(), f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state, seen, still = _load_state(path), set(), 0
    phone.browse()
    phone.menu("Preview")
    try:
        xml = phone.preview()
        while still < 4:  # the next batch can take a few seconds
            xml = withdraw(phone, phone.preview, state, log, xml)
            note_badges(xml, state)
            config.save(path, state)
            new = {t["title"] for t in parse_tiles(xml)} - seen
            still = 0 if new else still + 1
            seen |= new
            if still:
                time.sleep(3)
            phone.scroll(xml)
            xml = phone.preview()
    finally:
        config.save(path, state)
        phone.clean()
    phone.menu("Add more")
    log(f"preview: {len(seen)} videos")
    return state
