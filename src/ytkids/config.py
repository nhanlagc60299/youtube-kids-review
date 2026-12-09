"""Where things live: the parent's private data folder, the API key and the child profile.

Code and policy are public (this repo). Everything about a family – profile, channel decisions,
what was blocked, daily scans – stays in the data folder, outside the repo:
  $YTKIDS_DATA, default ~/.local/share/ytkids
"""
import datetime as dt
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("YTKIDS_DATA") or Path.home() / ".local/share/ytkids").expanduser()
KEY_FILE = Path.home() / ".config/ytkids/.env"


def asset(name):
    """docs/ or examples/: from the checkout, or bundled in the wheel as ytkids/_<name> (uvx installs)."""
    p = REPO / name
    return p if p.exists() else Path(__file__).parent / f"_{name}"


def load(name, default=None):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default


def save(name, obj):
    """Atomic write so a crash mid-run never leaves a half-written blocked.json."""
    p = DATA / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    tmp.replace(p)


def today():
    return dt.date.today().isoformat()


def run_dir():
    d = DATA / "runs" / today()
    d.mkdir(parents=True, exist_ok=True)
    return d


def profile():
    return load("profile.json", {})


def languages():
    """Languages the child may watch (ISO 639-1). Anything else is blocked."""
    return tuple(profile().get("languages") or ("vi", "en"))


def api_key():
    """YouTube Data API v3 key: $YT_API_KEY, else ~/.config/ytkids/.env (YT_API_KEY=... or the bare key)."""
    if os.environ.get("YT_API_KEY"):
        return os.environ["YT_API_KEY"]
    if KEY_FILE.exists():
        for line in KEY_FILE.read_text().splitlines():
            line = line.strip().removeprefix("export ").strip()
            if line.startswith("YT_API_KEY"):
                return line.split("=", 1)[1].strip().strip("'\"")
            if line and "=" not in line:
                return line
    raise RuntimeError(f"Missing YouTube API key: set YT_API_KEY or write it to {KEY_FILE}")
