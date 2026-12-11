"""MCP server: the review workflow as small tools with compact answers.

Why: reading feed.json (captions), backlog.json (500+ items) and the whole policy each run costs tens of
thousands of input tokens. These tools return only what the current step needs; details are fetched on
demand (video_details, search_rules). Run: `uv run --extra mcp ytkids-mcp` (stdio).
"""
from typing import Literal, NotRequired, TypedDict

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import config, policy, review

READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
READ_YT = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)

server = MCPServer(
    "youtube-kids-review",
    instructions="Tools for reviewing a child's YouTube Kids home feed against a family policy. "
                 "Start with get_profile; look up rules with search_rules instead of reading the whole policy. "
                 "Blocking itself happens in the browser; record it here with mark_blocked.")


def _short(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n - 1] + "…"


def _compact_video(v):
    return {"id": v["id"], "channel": v["channel"], "channel_status": v.get("channel_status"),
            "title": _short(v["title"], 100), "min": round(v.get("duration_s", 0) / 60),
            "flags": [_short(f, 80) for f in v.get("flags", [])],
            "lang_sample": [_short(s, 70) for s in v.get("lang_sample") or []]}


class Verdict(TypedDict):
    id: str
    verdict: Literal["pass", "block"]
    reason: str


class BlockedItem(TypedDict):
    id: str
    kind: Literal["video", "channel"]
    title: str
    channel_id: NotRequired[str]
    not_on_youtube_kids: NotRequired[bool]


class BacklogItem(TypedDict):
    id: str
    channel: str
    title: str
    reason: str


@server.tool(annotations=READ)
def get_profile() -> dict:
    """Child profile: name, age, allowed languages, learning goals, reply language, review page."""
    return config.profile()


@server.tool(annotations=READ)
def search_rules(query: str, limit: int = 3) -> dict:
    """Search the review policy; returns the best-matching sections and the list of all section titles.
    Query with flag or topic words, e.g. "lang_unknown", "channel ratio", "promotion score"."""
    return policy.search(query, limit)


@server.tool(annotations=READ_YT)
def review_feed(video_ids: list[str]) -> dict:
    """Fetch and pre-check home-feed videos not judged before (max 40 per call, rest returned as deferred).
    Returns compact rows (no captions) plus new channels with their severe/style ratios.
    Use video_details for description/captions of one video. Slow: ~5 s per video."""
    r = review.review_feed(video_ids)
    return {"videos": [_compact_video(v) for v in r["videos"]],
            "new_channels": [{k: c[k] for k in ("id", "name", "videos", "age_days", "flags", "severe_count",
                                                 "severe_pct", "style_count", "style_pct", "by_category", "bad_count")}
                             | {"bad_examples": [f'[{",".join(b["categories"]) or "halloween"}] {_short(b["title"], 80)}'
                                                 for b in c["bad"][:5]]}
                             for c in r["new_channels"]],
            "already_judged": r["already_judged"], "deferred": r["deferred"]}


@server.tool(annotations=READ)
def video_details(video_id: str, transcript_chars: int = 0) -> dict:
    """Stored details of a video from the latest scan: description, chapters, flags, language sample,
    words per minute, thumbnail path; captions only if transcript_chars > 0 (max 3000)."""
    v = review.video_details(video_id)
    if not v:
        return {"error": "not in any stored scan; run review_feed or promotion_candidates first"}
    v = dict(v)
    v["transcript"] = (v.get("transcript") or "")[:min(transcript_chars, 3000)] if transcript_chars else None
    return v


@server.tool(annotations=WRITE)
def save_verdicts(verdicts: list[Verdict]) -> dict:
    """Save pass/block verdicts (reason: one line, in the reply language) for videos from review_feed.
    Returns channels_to_block: ok channels with >= 3 blocked videos today or >= 10 in 7 days."""
    return review.save_verdicts(verdicts)


@server.tool(annotations=READ_YT)
def channel_report(channel_id: str, max_bad: int = 20) -> dict:
    """Scan ALL uploads of a channel: age, volume flags, severe/style ratios, bad titles with categories."""
    return review.channel_report(channel_id, max_bad=max_bad)


@server.tool(annotations=READ)
def find_channels(query: str) -> list:
    """Look up known channels by id or name part: status (ok|block), note, language, promote."""
    return review.find_channels(query)


@server.tool(annotations=WRITE)
def set_channel(channel_id: str, name: str, status: Literal["ok", "block"], note: str,
                lang: str | None = None, scanned: str | None = None) -> dict:
    """Add or update a channel decision. note: why (one line)."""
    return review.set_channel(channel_id, name, status, note, lang=lang, scanned=scanned)


@server.tool(annotations=READ)
def blocking_queue(limit: int = 30) -> dict:
    """Next old bad videos (backlog) to block this run, and how many remain."""
    bl = config.load("backlog.json", [])
    return {"items": [{"id": b["id"], "channel": b["channel"], "title": _short(b["title"], 80)} for b in bl[:limit]],
            "remaining": len(bl)}


@server.tool(annotations=READ)
def blocked_items(query: str = "") -> list:
    """Everything blocked so far (id, kind, title, channelId), optionally filtered by title/id part.
    Needed to re-block after YouTube Kids' "unblock all"."""
    q = query.casefold()
    return [b for b in config.load("blocked.json", []) if q in b["id"].casefold() or q in b.get("title", "").casefold()]


@server.tool(annotations=WRITE)
def mark_blocked(items: list[BlockedItem]) -> dict:
    """Record items blocked in the browser (verified "can't play"). not_on_youtube_kids=true: the video was
    never on YouTube Kids – only removed from the backlog. For a channel, id = the video used to block it."""
    return review.mark_blocked(items)


@server.tool(annotations=WRITE)
def unmark_blocked(ids: list[str]) -> dict:
    """Remove items the parent asked to unblock from the blocked list (after "unblock all" + re-blocking the rest)."""
    return {"removed": review.unmark_blocked(ids)}


@server.tool(annotations=WRITE)
def backlog_add(items: list[BacklogItem]) -> dict:
    """Queue old bad videos of an ok channel for gradual blocking (duplicates are skipped)."""
    return {"added": review.backlog_add(items)}


@server.tool(annotations=WRITE)
def reaudit_feed() -> dict:
    """After the criteria change: feed videos passed before that fail a title rule now are queued in the backlog;
    ok channels whose name fails a rule are listed to check again with channel_report."""
    r = review.reaudit_feed()
    return {"added": r["added"], "videos": [{k: _short(b[k], 90) for k in ("id", "channel", "title", "reason")}
                                            for b in r["backlog"][:50]], "channels": r["channels"]}


@server.tool(annotations=READ_YT)
def promotion_candidates(per_channel: int = 4) -> list:
    """Random clean 2–15 min videos from promote channels, never offered before, with thumbnail paths.
    Score them with the policy's quality rubric; use video_details for captions."""
    return [_compact_video(v) | {"thumb": v["thumb"], "words_per_min": v.get("words_per_min")}
            for v in review.candidates(per_channel)]


@server.tool(annotations=WRITE)
def record_picks(video_ids: list[str]) -> dict:
    """Remember scored promotion candidates (played or not) so they are never offered again."""
    return {"total": review.record_picks(video_ids)}


def main():
    server.run()


if __name__ == "__main__":
    main()
