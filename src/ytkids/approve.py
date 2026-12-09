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
    Claude has judged it (review_tiles, accept).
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
    captions, flags. No API quota. -> dict; "reject" is the reason it failed a hard gate, else None.
    A survivor is NOT approved yet: Claude reads it (and the thumbnail) and calls accept()."""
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
    return out | {"reject": "flags " + ", ".join(f[:40] for f in hard) if hard else None}


def _remember(rows, verdict):
    """Keep the verdict for good: a blocked video is never approved later (rejected_ids)."""
    review.save_verdicts([{"id": r["id"], "channelId": r.get("channel_id"), "channel": r.get("channel"), "title": r["title"],
                           "verdict": verdict, "reason": "app: " + (r["reject"] or "judged by content")} for r in rows])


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


def accept(ids):
    """Claude's verdict on the survivors of review_tiles: `ids` pass and become approvable, the rest do not."""
    path = f"runs/{config.today()}/approve_review.json"
    done, index = config.load(path, {}), config.load("approve_index.json", {})
    for r in done.values():
        if r["reject"] or "accepted" in r:
            continue
        r["accepted"] = r["id"] in ids
        if r["accepted"]:
            index.setdefault(key(r["title"]), []).insert(0, [round(minutes(r["dur"]) * 60), r["id"], f'reviewed: {r["channel"]}'])
    for verdict in (True, False):
        _remember([r for r in done.values() if r.get("accepted") is verdict], "pass" if verdict else "block")
    config.save(path, done)
    config.save("approve_index.json", index)
    return sum(r.get("accepted", False) for r in done.values())


def rejected_ids():
    """Videos already judged bad one by one (blocked, waiting to be blocked, or a block verdict)."""
    out = {b["id"] for f in ("blocked.json", "backlog.json") for b in config.load(f, [])}
    for f in (config.DATA / "runs").glob("*/feed_verdicts.json"):
        out |= {v["id"] for v in json.loads(f.read_text()) if v["verdict"] == "block"}
    return out


def approvable():
    """Index entries Claude has judged (accept). A trusted channel is not enough: one "0% bad" channel also
    carried a fighting series whose titles and captions raised no flag."""
    bad = rejected_ids()
    return {k: good for k, hits in config.load("approve_index.json", {}).items()
            if (good := [h for h in hits if h[2].startswith("reviewed:") and h[1] not in bad])}


def withdraw(phone, read, state, log):
    """Undo our own approvals that a later check turned down (state["withdraw"]: titles) if they are on screen."""
    xml = read()
    for title in [t["title"] for t in parse_tiles(xml) if t["approved"] and t["title"] in state.get("withdraw", [])]:
        now = next((t for t in parse_tiles(xml) if t["title"] == title and t["approved"]), None)
        spot = tappable(now["bounds"], xml) if now else None
        if spot:
            phone.tap(*spot)
            xml = read()
            if any(t["title"] == title and not t["approved"] for t in parse_tiles(xml)):
                state["withdraw"].remove(title)
                state["tiles"][title] = [False, "withdrawn"]
                state["approved"] -= 1
                log(f"withdrawn: {title[:70]}")
    return xml


def press(phone, read, state, title, why, log):
    """Press "+" on one tile and count it only if the app confirms. `read` returns the current screen or stops.
    A covered or moved tile stays "not in index", so it is tried again after the next scroll. -> the screen"""
    xml = read()  # fresh positions right before the tap
    now = next((u for u in parse_tiles(xml) if u["title"] == title and not u["approved"]), None)
    spot = tappable(now["bounds"], xml) if now else None
    if not spot:
        return xml
    phone.tap(*spot)
    xml = read()
    done = any(u["title"] == title and u["approved"] for u in parse_tiles(xml))
    state["tiles"][title] = [done, "approved, " + why if done else "tap not confirmed"]
    state["approved"] += done
    log(f'{state["approved"]} {"approved" if done else "NOT CONFIRMED"}: {title[:70]} ({why})')
    return xml


def run_channels(target=100, per_channel=8, scrolls=12, log=print):
    """When the tabs run dry (they hold ~300 videos): open the pages of trusted channels from their tiles. Judged
    videos get their own "+" pressed – never the channel's; up to `per_channel` others become "pending" for
    review_tiles(). So it takes two passes: collect, judge, then approve."""
    phone, path = Phone(), f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state = config.load(path, {"tiles": {}, "approved": 0})
    state.setdefault("pending", {})
    visited, trusted = set(state.get("channels_done", [])), config.load("approve_index.json", {})
    judged = config.load(f"runs/{config.today()}/approve_review.json", {})
    bad, ready = rejected_ids(), approvable()
    back = {key(t) for t in state.get("withdraw", [])}
    waiting_back = {h[2].removeprefix("reviewed: ") for k in back for h in trusted.get(k, [])}
    approved = {key(t) for t, v in state["tiles"].items() if v[0]}
    waiting = {h[2].removeprefix("reviewed: ") for k, hits in ready.items() if k not in approved for h in hits} | waiting_back
    opened = set()

    def walk(name):
        xml, noted = phone.channel(name), 0
        for _ in range(scrolls):
            xml = withdraw(phone, lambda: phone.channel(name), state, log)
            for t in parse_tiles(xml):
                title = t["title"]
                if t["approved"] or state["tiles"].get(title, [0, "not in index"])[1] != "not in index":
                    continue
                if lookup(ready, title, t["dur"]):
                    xml = press(phone, lambda: phone.channel(name), state, title, "channel page: " + name, log)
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
            if hit and spot and name not in opened and (name in waiting or name not in visited):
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
                    if state["approved"] >= target:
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
    """Walk the tabs and approve every tile Claude has judged good (accept) until `target` are
    approved. Other tiles are noted as "pending" for review_tiles(). An approval counts only after the app
    shows "Video Approved" on that tile."""
    phone = Phone()
    path = f"runs/{config.today()}/approve_cache.json"
    config.run_dir()
    state = config.load(path, {"tiles": {}, "approved": 0})
    state.setdefault("pending", {})
    try:
        for _ in range(rounds):
            for tab in TABS:
                xml = phone.open_tab(tab)
                for _ in range(scrolls):
                    xml = withdraw(phone, phone.browse, state, log)
                    index = approvable()  # re-read: review_tiles/accept add to it while we walk
                    for t in parse_tiles(xml):
                        title = t["title"]
                        if t["approved"] or state["tiles"].get(title, [False, "not in index"])[1] != "not in index":
                            continue  # misses are looked up again: the index grows between runs
                        hit = lookup(index, title, t["dur"])
                        state["tiles"][title] = [False, "not in index"]
                        if not hit:
                            state["pending"][title] = t["dur"]
                            continue
                        why = "indexed " + hit[2]
                        xml = press(phone, phone.browse, state, title, why, log)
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
