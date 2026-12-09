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
import xml.etree.ElementTree as ET

from concurrent.futures import ThreadPoolExecutor

from . import config, review, youtube
from .rules import categories, flags as video_flags, is_bad

MAX_MINUTES = 25
# Not approved from the browse tabs: seasonal/horror words, toy/prank/clickbait formats, hashtags, music videos.
SKIP = re.compile(r"ghost|halloween|monster|zombie|candy|surprise|fifa|highlights|lunar|santa|christmas|trailer|"
                  r"vevo|official video|\bmv\b|challenge|unbox|\btoys?\b|review|slime|prank|spider|witch|dragon|"
                  r"battle|fight|\bshorts?\b|#", re.I)
LEARN = re.compile(r"numberblocks|alphablocks|abc|learn|count|phonics|chữ|số|dạy|học|alphabet|colors?|shapes?", re.I)
LONG_FLAGS = {"over_20_min", "long_no_chapters"}
# Tabs of the app's home screen: label -> x of the chip (y is 108 on a 1600x900 screen).
TABS = {"Shows": 494, "Music": 660, "Learning": 845, "Explore": 1017, "All": 131}
# Screen areas in pixels (1600x900): tiles are tappable between these y values; bottom bar starts at ~756.
TILE_Y_MIN, TILE_Y_MAX = 130, 740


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
            b = list(map(int, re.findall(r"\d+", n.get("bounds", "0 0 0 0")))) if desc == "Approve video" else None
            cur = {"approved": desc == "Video Approved", "bounds": b}
            out.append(cur)
        elif cur is not None and text and "dur" not in cur and re.fullmatch(r"\d+:\d+(:\d+)?", text):
            cur["dur"] = text
        elif cur is not None and "dur" in cur and "title" not in cur and text \
                and text not in ("Home", "Search", "Your stuff", "Profile", "Parent approval mode"):
            cur["title"] = text
    return [t for t in out if "title" in t]


def title_screen(title, dur):
    """Cheap pre-check before any network call. -> reason it fails, or None."""
    if minutes(dur) > MAX_MINUTES:
        return "longer than 25 minutes"
    if SKIP.search(title) or categories(title) or is_bad(title):
        return "title"
    return None


def decide(video, channel):
    """video: row from review.review_feed; channel: {"ok": bool} for channels new to us, else None.
    -> (approve?, reason). Learning videos on a good channel may exceed 20 minutes (policy exception)."""
    flags = [f for f in video["flags"] if f != "lang_from_channel"]
    good_channel = video["channel_status"] == "ok" or bool(channel and channel["ok"])
    if good_channel and LEARN.search(video["title"]):
        flags = [f for f in flags if f not in LONG_FLAGS]
    if video["channel_status"] == "block" or (channel and not channel["ok"]):
        return False, "channel not ok"
    if flags:
        return False, "flags " + ",".join(f[:25] for f in flags)
    return True, "pass"


def channel_ok(report):
    """Unknown channel: clean flags, style < 3% and severe < 2% of all its uploads (the policy's keep zone)."""
    return not report["flags"] and report["style_pct"] < 3 and report["severe_pct"] < 2


class Phone:
    def __init__(self):
        self.adb = os.environ.get("YTKIDS_ADB", "adb")
        self.serial = os.environ.get("YTKIDS_ADB_SERIAL", "127.0.0.1:6610")
        self.env = {**os.environ, **({"ANDROID_ADB_SERVER_PORT": os.environ["YTKIDS_ADB_PORT"]}
                                     if "YTKIDS_ADB_PORT" in os.environ else {})}

    def run(self, *args):
        return subprocess.run([self.adb, "-s", self.serial, *args], capture_output=True, text=True, env=self.env).stdout

    def tiles(self):
        self.run("shell", "uiautomator", "dump", "/sdcard/ui.xml")
        return parse_tiles(self.run("exec-out", "cat", "/sdcard/ui.xml"))

    @property
    def scale(self):
        """Screen width / 1600: the layout constants below were measured at 1600x900; BlueStacks may be 1920x1080
        (fullscreen) and a tap at the wrong scale opens a video instead of a tab."""
        if not hasattr(self, "_scale"):
            m = re.search(r"(\d+)x(\d+)", self.run("shell", "wm", "size"))
            self._scale = int(m.group(1)) / 1600 if m else 1
        return self._scale

    def tap(self, x, y):
        self.run("shell", "input", "tap", str(round(x * self.scale)), str(round(y * self.scale)))

    def swipe(self, x1, y1, x2, y2, ms=400):
        self.run("shell", "input", "swipe", *(str(round(v * self.scale)) for v in (x1, y1, x2, y2)), str(ms))

    def clean(self):
        self.run("shell", "rm", "-f", "/sdcard/ui.xml")


def key(title):
    """Match key of a title as the app shows it vs as the API returns it."""
    return re.sub(r"\W+", " ", html.unescape(title).lower()).strip()[:40]


def build_index(channel_ids=None, per_channel=1000, workers=6, log=print):
    """Vet videos on the web ahead of time, so the app only needs a lookup. For every `ok` channel, list its
    uploads through the API (cheap, no captions) and keep videos that pass the title screen, are made for kids,
    1–25 min, and raise no flag. -> {key: [[seconds, video_id, channel], ...]} saved to <data>/approve_index.json."""
    allowed = config.languages()
    chans = [c for c in review.channels() if c["status"] == "ok" and (not channel_ids or c["id"] in channel_ids)]

    def one(c):
        ups = youtube.uploads(c["id"])[:per_channel]
        keep = []
        for v in youtube.videos([u[0] for u in ups]):
            sn, sec = v["snippet"], youtube.seconds(v["contentDetails"]["duration"])
            if not 60 <= sec <= MAX_MINUTES * 60 or not v["status"].get("madeForKids"):
                continue
            if title_screen(sn["title"], f"{sec // 60}:{sec % 60:02d}") or [f for f in video_flags(v, allowed) if f not in LONG_FLAGS]:
                continue
            keep.append((key(sn["title"]), sec, v["id"], c["name"]))
        log(f'{c["name"]}: {len(keep)} usable of {len(ups)}')
        return keep

    index = config.load("approve_index.json", {})  # merge: a run cut short by the daily API quota keeps earlier work
    with ThreadPoolExecutor(workers) as pool:
        for keep in pool.map(lambda c: _safe(one, c, log), chans):
            for k, sec, vid, name in keep:
                if [sec, vid, name] not in index.setdefault(k, []):
                    index[k].append([sec, vid, name])
    config.save("approve_index.json", index)
    return index


def _safe(fn, c, log):
    try:
        return fn(c)
    except Exception as e:  # one broken channel must not stop the rest (HTTP 403 = daily API quota used up)
        log(f'{c["name"]}: skipped ({type(e).__name__} {getattr(e, "code", "")})')
        return []


def lookup(index, title, dur):
    """Index hit for a tile (same title start and length within 2 s) -> [sec, id, channel] or None."""
    for sec, vid, name in index.get(key(title), []):
        if abs(sec - minutes(dur) * 60) <= 2:
            return [sec, vid, name]


def resolve(title, dur):
    """Video id of a tile (the app shows no ids or channels): yt-dlp search, matched by title start and length."""
    q = re.sub(r"[^\w\s|@!'’?,.&:\-]", "", title)[:100]
    lines = subprocess.run(["yt-dlp", "--flat-playlist", "-j", f"ytsearch4:{q}"],
                           capture_output=True, text=True, timeout=90).stdout.splitlines()
    for line in lines:
        j = json.loads(line)
        if abs((j.get("duration") or 0) - minutes(dur) * 60) <= 3 \
                and j["title"][:20].lower() == title[:20].lower().replace("&amp;", "&"):
            return j["id"]


def vet(title, dur, channels):
    """Full vetting of one tile; records the verdict and any new channel. -> (approve?, reason)"""
    why = title_screen(title, dur)
    if why:
        return False, why
    vid = resolve(title, dur)
    if not vid:
        return False, "not resolved"
    out = review.review_feed([vid], max_videos=1)
    if not out["videos"]:
        return False, "already judged"
    video = out["videos"][0]
    for rep in out["new_channels"]:
        ok = channel_ok(rep)
        channels[video["channelId"]] = {"ok": ok}
        review.set_channel(video["channelId"], rep["name"], "ok" if ok else "block",
                           f'approval vet: severe {rep["severe_pct"]}%, style {rep["style_pct"]}%')
    ok, why = decide(video, channels.get(video["channelId"]))
    review.save_verdicts([{"id": vid, "verdict": "pass" if ok else "block", "reason": "approval vet: " + why}])
    return ok, why


def run(target=100, rounds=3, scrolls=10, slow_vet=False, log=print):
    """Walk the tabs and approve every tile found in the web-vetted index (build_index) until `target` are
    approved. Tiles not in the index are skipped, or vetted one by one if slow_vet (about a minute each)."""
    phone = Phone()
    index = config.load("approve_index.json", {})
    path = config.run_dir() / "approve_cache.json"
    state = config.load(path.relative_to(config.DATA).as_posix(), {"tiles": {}, "channels": {}, "approved": 0})
    save = lambda: config.save(path.relative_to(config.DATA).as_posix(), state)
    phone.run("shell", "input", "keyevent", "KEYCODE_BACK")  # leave a video left open by an earlier misfire
    for _ in range(rounds):
        for tab, x in TABS.items():
            if state["approved"] >= target:
                break
            phone.tap(584, 840)  # Home
            time.sleep(2)
            phone.tap(x, 108)
            time.sleep(4)
            for _ in range(3):
                phone.swipe(800, 250, 800, 650, 300)
            for _ in range(scrolls):
                for t in phone.tiles():
                    if state["tiles"].get(t["title"], [False, "not in index"])[1] != "not in index" or t["approved"]:
                        continue  # misses are looked up again: the index grows between runs
                    hit = lookup(index, t["title"], t["dur"])
                    state["tiles"][t["title"]] = [True, "indexed " + hit[2]] if hit else \
                        list(vet(t["title"], t["dur"], state["channels"])) if slow_vet else [False, "not in index"]
                save()
                for t in phone.tiles():  # screen unchanged by vetting; read again for fresh bounds
                    verdict = state["tiles"].get(t["title"])
                    if t["approved"] or not verdict or not verdict[0] or not t["bounds"]:
                        continue
                    x1, y1, x2, y2 = (v / phone.scale for v in t["bounds"])
                    if y2 > TILE_Y_MAX or y1 < TILE_Y_MIN:
                        continue
                    phone.tap((x1 + x2) // 2, (y1 + y2) // 2)
                    time.sleep(1.5)
                    state["approved"] += 1
                    state["tiles"][t["title"]] = [None, "approved"]
                    log(f'approved {state["approved"]}: {t["title"][:70]}')
                    if state["approved"] >= target:
                        break
                save()
                if state["approved"] >= target:
                    break
                phone.swipe(800, 650, 800, 250, 500)
                time.sleep(2.5)
    phone.clean()
    return state
