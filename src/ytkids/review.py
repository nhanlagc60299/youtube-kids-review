"""The review workflow on the parent's data folder. Used by both the MCP server and the CLI.

Data files (in config.DATA):
  profile.json   child profile: name, languages, learning goals, review page
  channels.json  every channel met: {id, name, status: ok|block, note, lang?, promote?, only?, scanned?}
  blocked.json   everything actually blocked on YouTube Kids: {id, kind: video|channel, title, channelId?, blocked}
                 (for a channel, id is one of its videos – open it and pick "block whole channel")
  backlog.json   old bad videos of ok channels, blocked a few per run: {id, channel, title, reason}
  picks.json     ids of videos already scored for promotion (never offered twice)
  runs/<date>/   feed.txt, feed.json, feed_verdicts.json, candidates.json, cand_thumbs/
"""
import datetime as dt
import json
import random
import re
import urllib.request

from . import config, youtube
from .rules import categories, chapters, flags, is_bad, risk_stats
from .transcript import speech

APP = "app: "  # reason prefix of verdicts from the approval walk: "not approved", not "bad on the home feed"


def channels():
    return config.load("channels.json", [])


def seen_ids():
    """Video ids already judged in earlier home-feed scans."""
    out = set()
    for f in (config.DATA / "runs").glob("*/feed_verdicts.json"):
        out |= {v["id"] for v in json.loads(f.read_text())}
    return out


def channel_report(channel_id, name=None, max_bad=60):
    """All uploads of a channel -> volume flags, severe/style ratios and the bad titles."""
    ups = youtube.uploads(channel_id)
    week_ago = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    cf, age, total = youtube.channel_info(channel_id, sum(p >= week_ago for _, _, p in ups))
    bad = [{"id": vid, "title": t, "categories": categories(t)} for vid, t, _ in ups if is_bad(t)]
    return {"id": channel_id, "name": name, "age_days": age, "videos": total, "flags": cf,
            "bad_count": len(bad), **risk_stats([b["title"] for b in bad], len(ups)), "bad": bad[:max_bad]}


def review_feed(ids, max_videos=40):
    """Judge-ready data for home-feed videos not judged before. Captions are fetched for every video (needed
    for the language check); at most max_videos per run, the rest wait for the next run."""
    allowed = config.languages()
    rd = config.run_dir()
    feed_txt = rd / "feed.txt"
    old = feed_txt.read_text().split() if feed_txt.exists() else []
    feed_txt.write_text(" ".join(dict.fromkeys(old + list(ids))))
    seen = seen_ids()
    unseen = [i for i in dict.fromkeys(ids) if i not in seen]
    todo, deferred = unseen[:max_videos], unseen[max_videos:]
    status = {c["id"]: c["status"] for c in channels()}
    videos, new_ch = [], {}
    for v in youtube.videos(todo):
        sn, sec = v["snippet"], youtube.seconds(v["contentDetails"]["duration"])
        cid = sn["channelId"]
        item = {"id": v["id"], "channelId": cid, "channel": sn["channelTitle"],
                "channel_status": status.get(cid, "new"), "title": sn["title"],
                "description": sn.get("description", "")[:400],
                "chapters": [f"{t} {n}" for t, n in chapters(sn.get("description"))][:60],
                "duration_s": sec, "flags": flags(v, allowed)}
        if item["channel_status"] != "block":  # blocked channel: nothing to judge, save the caption request
            sp, sp_flags = speech(v["id"], sec, trusted=item["channel_status"] == "ok", allowed=allowed)
            item.update(sp)
            item["flags"] += sp_flags
        videos.append(item)
        if cid not in status:
            new_ch.setdefault(cid, sn["channelTitle"])
    new_channels = [channel_report(cid, name) for cid, name in new_ch.items()]
    prev = config.load(f"runs/{config.today()}/feed.json", {"videos": [], "new_channels": []})
    keep = {v["id"] for v in videos}
    config.save(f"runs/{config.today()}/feed.json",
                {"videos": [v for v in prev["videos"] if v["id"] not in keep] + videos,
                 "new_channels": prev["new_channels"] + new_channels})
    return {"videos": videos, "new_channels": new_channels,
            "already_judged": len(set(ids)) - len(unseen), "deferred": deferred}


def candidates(per_channel=4):
    """Promotion candidates: random clean 2–15 min videos from `promote` channels, never offered before."""
    allowed = config.languages()
    seen = set(config.load("picks.json", []))
    for f in ("blocked.json", "backlog.json"):
        seen |= {b["id"] for b in config.load(f, [])}
    thumbs = config.run_dir() / "cand_thumbs"
    thumbs.mkdir(exist_ok=True)
    result = []
    for c in channels():
        if not c.get("promote") or c["status"] != "ok":
            continue
        only = re.compile(c["only"], re.I) if c.get("only") else None  # only this series (e.g. VTV7 KIDS)
        pool = [v for v, t, _ in youtube.uploads(c["id"])
                if v not in seen and not is_bad(t) and "#short" not in t.lower() and (not only or only.search(t))]
        kept = 0
        for v in youtube.videos(random.sample(pool, min(len(pool), per_channel * 3))):  # spare for the length filter
            sec = youtube.seconds(v["contentDetails"]["duration"])
            if not (120 <= sec <= 900) or not v["status"].get("madeForKids") or kept >= per_channel:
                continue
            sn = v["snippet"]
            thumb = thumbs / f'{v["id"]}.jpg'
            urllib.request.urlretrieve(sn["thumbnails"]["medium"]["url"], thumb)
            sp, sp_flags = speech(v["id"], sec, trusted=True, allowed=allowed)
            result.append({"id": v["id"], "channel": c["name"], "title": sn["title"],
                           "description": sn.get("description", "")[:600],
                           "chapters": [f"{t} {n}" for t, n in chapters(sn.get("description"))][:60],
                           "duration_s": sec, "thumb": str(thumb), "flags": flags(v, allowed) + sp_flags, **sp})
            kept += 1
    config.save(f"runs/{config.today()}/candidates.json", result)
    return result


def video_details(video_id):
    """A video's stored record from the latest run that has it (feed or candidates)."""
    for d in sorted((config.DATA / "runs").glob("*"), reverse=True):
        for name in ("feed.json", "candidates.json"):
            f = d / name
            if f.exists():
                data = json.loads(f.read_text())
                for v in data["videos"] if isinstance(data, dict) else data:
                    if v["id"] == video_id:
                        return v
    return None


def save_verdicts(verdicts):
    """Store pass/block verdicts for today's feed. -> channels that crossed the feed rule
    (>= 3 blocked in this scan, or >= 10 in 7 days) and should be blocked whole."""
    info = {v["id"]: v for v in config.load(f"runs/{config.today()}/feed.json", {"videos": []})["videos"]}
    path = f"runs/{config.today()}/feed_verdicts.json"
    stored = {v["id"]: v for v in config.load(path, [])}
    for v in verdicts:
        meta = info.get(v["id"]) or v  # tiles from the app bring their own title and channel
        stored[v["id"]] = {"id": v["id"], "channelId": meta.get("channelId"), "channel": meta.get("channel"),
                           "title": meta.get("title"), "verdict": v["verdict"], "reason": v.get("reason", "")}
    config.save(path, list(stored.values()))
    week_ago = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    today_n, week_n = {}, {}
    for f in (config.DATA / "runs").glob("*/feed_verdicts.json"):
        if f.parent.name < week_ago:
            continue
        for v in json.loads(f.read_text()):
            if v["verdict"] == "block" and v.get("channelId") and not v.get("reason", "").startswith(APP):
                week_n[v["channelId"]] = week_n.get(v["channelId"], 0) + 1
                if f.parent.name == config.today():
                    today_n[v["channelId"]] = today_n.get(v["channelId"], 0) + 1
    ok = {c["id"] for c in channels() if c["status"] == "ok"}
    cross = sorted(c for c in ok if today_n.get(c, 0) >= 3 or week_n.get(c, 0) >= 10)
    return {"saved": len(verdicts), "channels_to_block": cross}


def reaudit_feed():
    """The criteria changed: home-feed videos passed in earlier scans that fail a title rule now go to the backlog
    (blocked a few per run), and `ok` channels whose name fails a rule are listed to look at again.
    -> {"backlog": [items], "added": n, "channels": [{id, name, categories}]}"""
    last = {}
    for f in sorted((config.DATA / "runs").glob("*/feed_verdicts.json")):
        for v in json.loads(f.read_text()):
            if not v.get("reason", "").startswith(APP):
                last[v["id"]] = v
    items = [{"id": v["id"], "channel": v.get("channel") or "", "title": v["title"],
              "reason": "new criteria: " + ", ".join(cats)}
             for v in last.values() if v["verdict"] == "pass" and (cats := categories(v.get("title") or ""))]
    chans = [{"id": c["id"], "name": c["name"], "categories": cats} for c in channels()
             if c["status"] == "ok" and (cats := categories(c["name"]))]
    return {"backlog": items, "added": backlog_add(items), "channels": chans}


def set_channel(channel_id, name, status, note="", **extra):
    chans = channels()
    c = next((c for c in chans if c["id"] == channel_id), None)
    if c is None:
        c = {"id": channel_id}
        chans.append(c)
    c.update({"name": name, "status": status, "note": note, **{k: v for k, v in extra.items() if v is not None}})
    config.save("channels.json", chans)
    return c


def find_channels(query, limit=10):
    q = query.casefold()
    return [c for c in channels() if q in c["id"].casefold() or q in c["name"].casefold()][:limit]


def backlog_add(items):
    bl = config.load("backlog.json", [])
    have = {b["id"] for b in bl} | {b["id"] for b in config.load("blocked.json", [])}
    new = [i for i in items if i["id"] not in have]
    config.save("backlog.json", bl + new)
    return len(new)


def mark_blocked(items):
    """Record blocks done in the browser. Items not on YouTube Kids at all are only dropped from the backlog."""
    blocked = config.load("blocked.json", [])
    have = {b["id"] for b in blocked}
    for i in items:
        if not i.get("not_on_youtube_kids") and i["id"] not in have:
            blocked.append({"id": i["id"], "kind": i.get("kind", "video"), "title": i.get("title", ""),
                            **({"channelId": i["channel_id"]} if i.get("channel_id") else {}),
                            "blocked": config.today()})
    config.save("blocked.json", blocked)
    done = {i["id"] for i in items}
    bl = config.load("backlog.json", [])
    config.save("backlog.json", [b for b in bl if b["id"] not in done])
    return {"blocked_total": len(blocked), "backlog_left": len(bl) - sum(b["id"] in done for b in bl)}


def unmark_blocked(ids):
    """After "unblock all" on YouTube Kids: drop the items the parent wanted back from blocked.json."""
    blocked = config.load("blocked.json", [])
    config.save("blocked.json", [b for b in blocked if b["id"] not in set(ids)])
    return len(blocked) - len(config.load("blocked.json", []))


def record_picks(ids):
    picks = config.load("picks.json", [])
    config.save("picks.json", picks + [i for i in ids if i not in picks])
    return len(config.load("picks.json", []))
