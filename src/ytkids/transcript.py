"""Video data and captions through yt-dlp: one yt-dlp call per video, files fetched directly."""
import json
import subprocess
import threading
import time
import urllib.error
import urllib.request

from .language import lang_check
from .rules import BAD_TITLE


class Unavailable(RuntimeError):
    """YouTube did not answer. Try again later: it says nothing about the video."""


def ytdlp(*args, timeout=120):
    """yt-dlp's JSON lines. No output because of an error is Unavailable, not an empty result."""
    try:
        r = subprocess.run(["yt-dlp", "-j", "--no-warnings", *args], capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        raise Unavailable(type(e).__name__) from e
    if r.returncode and not r.stdout.strip():
        raise Unavailable((r.stderr.strip().splitlines() or ["no answer"])[-1][:200])
    return [json.loads(line) for line in r.stdout.splitlines()]


def video_info(video_id):
    """Title, length, channel, storyboard and caption links ("--" so ids starting with "-" are not options)."""
    return (ytdlp("--skip-download", "--", video_id) or [{}])[0]


# Seconds between caption files, over all threads. It does not lift the limit: YouTube refused after ~40 files both
# without a gap and with this one, for hours. Plan on ~40 new captions per run, the rest stay open for the next.
GAP = 4
_turn, _pace = threading.Lock(), {"next": 0.0, "shut": 0.0}


def captions_file(url):
    """A caption file at a pace YouTube accepts. Once it refuses (HTTP 429, lasts a while), stop asking for 10 minutes."""
    with _turn:
        if time.monotonic() < _pace["shut"]:
            raise Unavailable("captions refused a moment ago (HTTP 429)")
        time.sleep(max(0, _pace["next"] - time.monotonic()))
        _pace["next"] = time.monotonic() + GAP
    try:
        return fetch(url)
    except Unavailable as e:
        if "429" in str(e):
            _pace["shut"] = time.monotonic() + 600
        raise


def fetch(url, waits=(2, 8)):
    """Bytes of a file on YouTube. Network and server errors are tried again, then Unavailable."""
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except OSError as e:
            if wait is None or isinstance(e, urllib.error.HTTPError) and e.code < 500:
                raise Unavailable(str(e)) from e
            time.sleep(wait)


def parse_cues(raw):
    """json3 captions -> list of cue texts, empty ones dropped."""
    ev = json.loads(raw or "{}").get("events", [])
    cues = (" ".join("".join(seg.get("utf8", "") for seg in e.get("segs", [])).split()) for e in ev)
    return [c for c in cues if c]


def transcript(info, allowed=("vi", "en")):
    """Speech-recognition captions in the ORIGINAL spoken language ("<lang>-orig"), else the channel's own
    captions. -> (cues, language code) or (None, None) when the video has none."""
    auto = {k: v for k, v in (info.get("automatic_captions") or {}).items() if k.endswith("-orig")}
    for tracks in (auto, info.get("subtitles") or {}):
        for lang in sorted(tracks, key=lambda k: k[:2] not in allowed):
            url = next((f["url"] for f in tracks[lang] if f.get("ext") == "json3"), None)
            if url:
                return parse_cues(captions_file(url)), lang.removesuffix("-orig")
    return None, None


def speech(video_id, sec, trusted=False, allowed=("vi", "en"), info=None):
    """Caption fields + flags: bad words in speech, and the 3-sentence language check.
    trusted = channel already approved (status ok): unknown language falls back to the channel's language."""
    try:
        cues, _ = transcript(info or video_info(video_id), allowed)
    except Unavailable:
        return {"transcript": None}, ["no_subtitles", "lang_unknown:caption_error"]
    sample, lang_flags = lang_check(cues, video_id, allowed)
    if trusted:
        lang_flags = ["lang_from_channel" if f.startswith("lang_unknown") else f for f in lang_flags]
    if cues is None:
        return {"transcript": None}, ["no_subtitles"] + lang_flags
    text = " ".join(cues)
    bad = [text[max(m.start() - 40, 0):m.end() + 40] for m in BAD_TITLE.finditer(text)][:3]
    return ({"transcript": text[:3000], "words_per_min": round(len(text.split()) / max(sec / 60, 1)),
             "lang_sample": sample},
            [f"bad_speech:…{b}…" for b in bad] + lang_flags)
