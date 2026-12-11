# MCP tools

English · [Tiếng Việt](../vi/mcp-tools.md)

Server `youtube-kids` (`src/ytkids/mcp_server.py`, official MCP Python SDK 2.x, stdio). The plugin
starts it with `uv run --extra mcp ytkids-mcp`.

## Why a server, and why compact answers
A daily run used to read whole files: the feed with captions, a 500-item backlog, the full policy.
Each tool now returns only what the current step needs, and details come on demand:

| Step | Before (raw file) | Tool | After |
|---|---|---|---|
| promotion candidates (38) | 84 k chars | `promotion_candidates` | 13 k |
| backlog | 99 k chars | `blocking_queue(30)` | 4.5 k |
| policy | 8.7 k chars | `search_rules(query)` | 1.3 k per section |

Claude Code also defers MCP tool schemas (Tool Search): the 16 schemas (~8 k chars) load only when a
tool is searched for, so they cost nothing in sessions that never use them.

Design rules for new tools: few, task-level tools (not one per file); short descriptions that say
when to call them; compact rows by default and a details tool for the rest; `readOnlyHint`/
`openWorldHint` annotations so clients can auto-approve reads.

## Tools
| Tool | Kind | What it does |
|---|---|---|
| `get_profile` | read | child name, languages, learning goals, reply language, review page |
| `search_rules(query, limit)` | read | best-matching policy sections + all section titles |
| `review_feed(video_ids)` | YouTube | pre-check unjudged feed videos (≤ 40/call), new channels with ratios |
| `video_details(id, transcript_chars)` | read | stored description, chapters, flags, captions on request |
| `save_verdicts(verdicts)` | write | store pass/block; returns `channels_to_block` (feed rule) |
| `channel_report(channel_id, max_bad)` | YouTube | all uploads: age, volume flags, severe/style ratios, bad titles |
| `find_channels(query)` | read | known channels by id/name |
| `set_channel(...)` | write | add/update a channel decision |
| `blocking_queue(limit)` | read | next backlog items to block |
| `blocked_items(query)` | read | everything blocked (for re-blocking after "unblock all") |
| `mark_blocked(items)` | write | record verified blocks, drop them from the backlog |
| `unmark_blocked(ids)` | write | remove items the parent unblocked |
| `backlog_add(items)` | write | queue old bad videos of an ok channel |
| `reaudit_feed()` | write | after a criteria change: passed feed videos that fail a rule now → backlog; ok channels to re-check |
| `promotion_candidates(per_channel)` | YouTube | clean 2–15 min videos from promote channels + thumbnails |
| `record_picks(video_ids)` | write | never offer these candidates again |

Writes only touch the private data folder (atomic file replace). Blocking itself is done by Claude
in the browser; the server never controls YouTube Kids.
