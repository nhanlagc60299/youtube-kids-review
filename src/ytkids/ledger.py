"""The family's own list of approvals, kept in the data folder: approved.json. YouTube Kids only shows it.

The app's approval list can be cleared at any time (content setting changed, profile recreated, app reset).
This ledger is the source of truth: every video the parent wants approved, which list it is on ("core" all year,
or "seasonal" with its season) and when the app last showed it as approved. `recheck` compares the app with it
and flags a cleared list; `ytkids restore` approves the missing videos again without judging them again;
`ytkids backup` copies it (and the other decisions) out of the machine, e.g. into a Google Drive folder.

approved.json: {"videos": {id: {title, dur, channel, list, season, want, approved_on, last_seen}},
                "checks": [{date, expected, seen, cleared}]}
want: "approved" (in the app: always for the core list, in its season for the seasonal list)
    | "withdrawn" (judged bad later, never again).
"""
import datetime as dt
import os
import shutil
import subprocess
from pathlib import Path

from . import approve, config, seasons

FILE = "approved.json"
CLEARED = 0.2  # fewer than this share of the expected approvals in the app's preview: the list was cleared
MIN_EXPECTED = 20  # too few approvals to tell a cleared list from a preview that missed some
KEEP = 30  # daily snapshots kept in <data>/backups
FILES = ("approved.json", "approve_index.json", "blocked.json", "backlog.json", "channels.json", "picks.json",
         "profile.json")


def load():
    led = config.load(FILE, {})
    led.setdefault("videos", {})
    led.setdefault("checks", [])
    return led


def _id(v):
    return v.get("id") or "title:" + approve.key(v["title"])


def rebuild():
    """Bring the ledger up to date with the approval walks (any day). Keeps list/season set earlier.
    -> the ledger"""
    led, seen = load(), {}
    for date, state in approve._runs():
        for title in state.get("confirmed", []):
            seen[title] = date
    current = {_id(v): v for v in approve.approved_videos()}
    for vid, v in current.items():
        old = led["videos"].get(vid, {})
        season = v.get("season") or old.get("season")
        led["videos"][vid] = {"title": v["title"], "dur": v["dur"], "channel": v["channel"],
                              "list": "seasonal" if season else "core", "season": season, "want": "approved",
                              "approved_on": old.get("approved_on", v["date"]),
                              "last_seen": max(filter(None, (old.get("last_seen"), seen.get(v["title"]))), default=None)}
    for vid, v in led["videos"].items():
        if vid not in current and v["want"] == "approved" and v["list"] == "core":
            v["want"] = "withdrawn"  # a seasonal video withdrawn at the end of its season stays wanted next year
        elif vid not in current and v["list"] == "seasonal" and vid in approve.rejected_ids():
            v["want"] = "withdrawn"
    config.save(FILE, led)
    return led


def expected(led=None, today=None):
    """Videos that must be in the app now: {id: entry}. The core list always, the seasonal list in its season."""
    return {k: v for k, v in (led or load())["videos"].items() if v["want"] == "approved"
            and (v["list"] == "core" or seasons.in_season(v["season"], today))}


def check(state):
    """After a look at the app's preview (approve.check_preview): note which expected videos it showed and say
    whether the app's list looks cleared. -> {expected, seen, missing: [entry], cleared}"""
    led = rebuild()
    want = expected(led)
    shown = set(state.get("confirmed", []))
    for v in led["videos"].values():
        if v["title"] in shown:
            v["last_seen"] = config.today()
    missing = [v | {"id": k} for k, v in want.items() if v["title"] not in shown]
    seen = len(want) - len(missing)
    cleared = len(want) >= MIN_EXPECTED and seen < CLEARED * len(want)
    led["checks"] = (led["checks"] + [{"date": config.today(), "expected": len(want), "seen": seen,
                                       "cleared": cleared}])[-90:]
    config.save(FILE, led)
    return {"expected": len(want), "seen": seen, "missing": missing, "cleared": cleared}


def backup(dest=None, log=print):
    """Copy the family's decisions out of the data folder: a dated snapshot in <data>/backups (last KEEP days),
    and, when profile.backup_dir (or $YTKIDS_BACKUP) is set, into that folder: the latest files at its top and
    dated snapshots in its history/ (last KEEP). Point it at a synced cloud folder, e.g. Google Drive for desktop
    (~/Library/CloudStorage/GoogleDrive-…/My Drive/ytkids-backup). If the folder is a git repository (a private
    one!), it is also committed and pushed. -> the files copied"""
    rebuild()
    names = [n for n in FILES if (config.DATA / n).exists()]

    def snapshot(root):
        snap = root / config.today()
        snap.mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy2(config.DATA / n, snap / n)
        for old in sorted(p for p in root.iterdir() if p.is_dir())[:-KEEP]:
            shutil.rmtree(old)

    snapshot(config.DATA / "backups")
    dest = dest or config.profile().get("backup_dir") or os.environ.get("YTKIDS_BACKUP")
    if dest:
        dest = Path(dest).expanduser()
        dest.mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy2(config.DATA / n, dest / n)
        snapshot(dest / "history")
        if (dest / ".git").exists():
            git = lambda *a: subprocess.run(["git", "-C", str(dest), *a], capture_output=True, text=True)
            git("add", *names, "history")
            if git("diff", "--cached", "--quiet").returncode:
                git("commit", "-m", f"backup {dt.datetime.now():%Y-%m-%d %H:%M}")
                if git("remote").stdout.strip():
                    r = git("push")
                    log("pushed" if r.returncode == 0 else f"push failed: {r.stderr.strip()[:200]}")
            else:
                log("backup: nothing changed")
    return names


def restore_files(src):
    """Copy a backup (a snapshot folder or the backup repository) back into an empty or broken data folder.
    Never overwrites a newer file. -> the files copied"""
    src, done = Path(src).expanduser(), []
    for n in FILES:
        f, to = src / n, config.DATA / n
        if f.exists() and (not to.exists() or to.stat().st_mtime < f.stat().st_mtime):
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, to)
            done.append(n)
    return done
