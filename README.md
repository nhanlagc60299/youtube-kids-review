# youtube-kids-review

English · [Tiếng Việt](README.vi.md)

A Claude Code plugin that reviews a young child's **YouTube Kids home feed every day** against a family
policy, blocks what fails it, and plays a few good learning videos so the feed recommends more of them.
Built for a Vietnamese–English family; languages and learning goals are configurable.

- **Policy first:** only allowed languages, no Halloween/scary content, no brain rot, no violence,
  pranks, Elsagate or unboxing – and *a false block is better than a miss*. See
  [docs/en/criteria.md](docs/en/criteria.md).
- **Automatic pre-checks:** title categories, chapter titles, a 3-sentence language check on the
  captions (first, random middle, last), bulk-upload/AI-farm detection, per-channel risk ratios.
- **Claude decides and acts:** the skill judges each video (thumbnail, title, flags), blocks videos or
  whole channels on youtubekids.com through Claude in Chrome, and records everything.
- **Small context:** an MCP server answers each step compactly instead of Claude reading raw files.

## How it works

```
YouTube Kids home feed ──(Claude in Chrome)──▶ video ids
        │
        ▼
MCP server "youtube-kids" (src/ytkids)            Claude (skill youtube-kids-review)
  review_feed ── YouTube Data API + yt-dlp ──▶   judges pass/block with search_rules
  channel_report, promotion_candidates            blocks in Chrome, then mark_blocked
  save_verdicts, mark_blocked, …  ◀──────────────  plays good videos, record_picks
        │
        ▼
Private data folder ($YTKIDS_DATA, default ~/.local/share/ytkids) – never in the repo
```

Measured on real data, the compact tool answers cut what Claude reads per step by 85–95%
(38 candidates: 84 k → 13 k characters; backlog: 99 k → 4.5 k; policy: 8.7 k → 1.3 k per section).
See [docs/en/mcp-tools.md](docs/en/mcp-tools.md). Approved-content mode: [docs/en/approval-mode.md](docs/en/approval-mode.md).

## Setup

Requirements: [Claude Code](https://claude.com/claude-code) with Claude in Chrome, [uv](https://docs.astral.sh/uv/),
a YouTube Data API v3 key (free, read-only public data).

1. Install the plugin:
   ```
   /plugin marketplace add nhanlagc60299/youtube-kids-review
   /plugin install youtube-kids-review@youtube-kids-review
   ```
2. Create your private data folder and profile:
   ```
   uvx --from git+https://github.com/nhanlagc60299/youtube-kids-review ytkids init
   ```
   Edit `~/.local/share/ytkids/profile.json` (child name, `languages`, `learning_goals`, `reply_language`).
3. Put your API key in `~/.config/ytkids/.env` as `YT_API_KEY=...` (or set the `YT_API_KEY` env var).
4. In Chrome, sign in to YouTube Kids on the child's profile, then ask Claude: *"review YouTube Kids"*.
   For a daily run, create a scheduled task with that prompt.

Optional: [review-page/index.html](review-page/index.html) is a phone-friendly page for the parent
(blocked items, unblock buttons, videos played) published as a Claude artifact; put its slug in
`profile.review_page`.

## Privacy

The repo holds code and policy only. Profile, channel decisions, blocked lists and daily scans stay in
your data folder. The API key is read from your home folder and never printed. Claude never types
passwords, never changes the YouTube Kids content level and never clears watch history.

## Development

```
uv run --extra mcp python -m unittest discover -s tests   # tests
uv run ytkids title "Spiderman Elsa prank"                # try the title rules
uv run ytkids scan UCxxxx                                 # ratios of a channel
uv run --extra mcp ytkids-mcp                             # MCP server on stdio
```

Contributions are welcome – keywords for more languages, channel notes, better heuristics. Read
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
