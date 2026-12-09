"""Captions through yt-dlp: one file per video (YouTube rate-limits with HTTP 429)."""
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .language import lang_check
from .rules import BAD_TITLE


def parse_cues(raw):
    """json3 captions -> list of cue texts, empty ones dropped."""
    ev = json.loads(raw).get("events", [])
    cues = (" ".join("".join(seg.get("utf8", "") for seg in e.get("segs", [])).split()) for e in ev)
    return [c for c in cues if c]


def transcript(video_id, allowed=("vi", "en")):
    """Speech-recognition captions in the ORIGINAL spoken language ("<lang>-orig"), else the channel's own
    captions. -> (cues, language code of the file) or (None, None)."""
    if not shutil.which("yt-dlp"):
        return None, None
    for opts in (["--write-auto-subs", "--sub-langs", ".*-orig"], ["--write-subs", "--sub-langs", "all"]):
        with tempfile.TemporaryDirectory() as d:
            try:  # "--" so ids starting with "-" are not read as options
                subprocess.run(["yt-dlp", "--skip-download", *opts, "--sub-format", "json3",
                                "-o", f"{d}/%(id)s", "--", video_id], capture_output=True, timeout=90)
            except subprocess.TimeoutExpired:
                return None, None
            files = sorted(Path(d).glob("*.json3"), key=lambda f: f.name.split(".")[-2][:2] not in allowed)
            out = (parse_cues(files[0].read_text()), files[0].name.split(".")[-2].removesuffix("-orig")) if files else None
        time.sleep(2)  # ponytail: fixed pause against HTTP 429; raise it if YouTube still throttles
        if out:
            return out
    return None, None


def speech(video_id, sec, trusted=False, allowed=("vi", "en")):
    """Caption fields + flags: bad words in speech, and the 3-sentence language check.
    trusted = channel already approved (status ok): unknown language falls back to the channel's language."""
    cues, _ = transcript(video_id, allowed)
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
