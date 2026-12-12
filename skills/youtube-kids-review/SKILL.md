---
name: youtube-kids-review
description: Daily review of a child's YouTube Kids home feed against the family policy – pre-checks every new video (language, scary/Halloween, brain rot, violence…), blocks bad videos and channels through Claude in Chrome, unblocks what the parent asks, plays a few good learning videos to steer recommendations, and updates the parent's review page. Use whenever the parent says "review YouTube Kids", "scan again", "block it", "unblock", "filter videos for my kid", "add good videos", or in Vietnamese "duyệt youtube kids", "scan lại", "quét lại", "chặn đi", "chặn hết", "mở chặn đi", "lọc video cho bé", "thêm video phù hợp", asks about the review page, or when the daily scheduled review runs.
---

# YouTube Kids review

The child watches freely in YouTube Kids (a preschool content level, not "approved content only").
Claude scans the child's home feed every day and blocks what fails the policy. The parent wants to be
involved as little as possible, and **a false block is better than a miss**.

Tools come from the plugin's MCP server `youtube-kids` (load them with ToolSearch if deferred). They
return compact answers on purpose: do not read the data files directly, ask the tools.
- `get_profile` – child name, allowed languages, learning goals, **reply language**, review page.
  Call it first. Write every verdict reason, page text and report in `reply_language`.
- `search_rules(query)` – the policy, one section at a time. Look up a flag or topic when you need it
  (e.g. "lang_unknown", "whole channel", "quality rubric"); don't guess rules.
- Browser steps: [references/blocking.md](references/blocking.md).
- If `profile.content_mode` is `"approved"` (parent-approved content only): approve vetted videos one by one in the
  Android app – read [references/approving.md](references/approving.md) first. Never approve a collection or a
  channel. Channels the parent approved whole still show all their videos, so the scan below still blocks there;
  skip step 5 (there are no recommendations to steer).
- When the parent changes the criteria (e.g. "loại phim hoạt hình"), re-check what passed before: MCP
  `reaudit_feed()` for the home feed, `ytkids reaudit` for approvals (see `search_rules("criteria change")`).

## Permissions
The parent grants standing permission for this workflow: open Chrome (Claude in Chrome, signed in to
YouTube Kids on the child's profile), scan, block, and unblock what the parent asked for – without
asking again. You may solve the "parents only" math check. If YouTube Kids asks for a password,
sign-in or passkey: stop that part and note it in the report; never type a password.
Only press Block, and "Unblock videos" inside the unblock flow. Never change the content level,
clear or pause watch history, or delete the profile. If Chrome is not connected, report
"Not scanned: Chrome not available – next run" and stop.

## Each run

### 1. Collect the home feed
Open `https://www.youtubekids.com/?hl=<profile.youtube_kids_hl>` and read video ids with javascript_tool
(return at most 70 ids per call – long results get cut; never return hrefs with query strings):
`window.__ids=[...new Set([...document.querySelectorAll('[href*="watch"]')].map(x=>(x.getAttribute('href').match(/v=([\w-]{11})/)||[])[1]).filter(Boolean))]; window.__ids.length`
then `window.__ids.slice(0,70).join(' ')`, `slice(70,140)`… If the page has categories, open each and collect more.

### 2. Judge
`review_feed(video_ids)` → compact rows for videos not judged before, plus `new_channels`.
- **New channels:** decide with `search_rules("whole channel")` (style gate / volume flags /
  `style_pct` ≥ 3% → severe ratio → feed rule). Then `set_channel(id, name, "block"|"ok", note)`.
  For an `ok` channel, queue its real bad titles with `backlog_add` (drop false positives such as
  "Pumpkin Pie", "bí ngô" the vegetable, Cookie Monster/Grover).
- **Videos:** use title, flags and `lang_sample`; `video_details(id)` for description/chapters,
  `video_details(id, transcript_chars=1500)` only when speech matters. Look at thumbnails by
  screenshotting the home page while scrolling (scale 0.5, ~12 tiles per shot). Verdict `pass` or
  `block` + one-line reason. Videos of `block` channels need no verdict detail ("channel blocked").
- `save_verdicts([...])` for EVERY video returned (that is the "already judged" list). If it returns
  `channels_to_block`, set those channels to `block`.
- Review page (if `profile.review_page.artifact_slug`): `videos/{id}` for each new block (decision
  `pending`), `channels/{id}` for each newly blocked channel (status block, `video` = one of its ids).

### 3. Unblock (before blocking)
If the review page has `videos/` or `channels/` with decision `unblock`: YouTube Kids web can only
unblock EVERYTHING. Follow "Unblock" in references/blocking.md: unblock all → immediately re-block
everything from `blocked_items()` except the parent's picks → `unmark_blocked(ids)`; set those
channels `ok`; page decision `ok`, reason + "(unblocked at parent's request <date>)". Never stop
between unblock-all and re-blocking; if forced to, list what is exposed in the report.

### 4. Block
Order: page channels `pending` → page videos `pending` → `blocking_queue(100)`. Block videos with the
fast script in references/blocking.md (about 10 s each), verify "can't play" in one pass, then `mark_blocked([...])` (`not_on_youtube_kids: true`
when it was never playable) and set the page decision `blocked`.

**Re-scan after blocking.** YouTube Kids refills every blocked tile at once with videos nobody has judged
(seen 10/12/2026: adult vlogs and love-song covers right after a run). After each blocking round, reopen
the home page and repeat steps 1, 2 and 4 until every id on it is already judged – at most 5 rounds; report
what is left if you stop there. Never end a run on a blocking round. The phone app can still show videos the
web home page does not list, so say "web home page clean", not "everything clean".

### 5. Steer recommendations with good videos
1. `promotion_candidates(4)`. Score each with `search_rules("quality rubric")`, reading title, flags,
   `words_per_min` and the thumbnail (Read the `thumb` file). Keep videos that pass every gate and
   score ≥ 6/8; choose 5, preferring the profile's first language and current learning goals, ≤ 2
   per channel.
2. Check each opens on YouTube Kids (wait 5 s, get_page_text; skip "can't play"). Then play each one
   muted (find the "Mute" button; mute stays on) for ≥ 60 s: one video per browser_batch, 6 × 10 s
   waits, confirm the time shows ≥ 1:00. Press nothing else.
3. `record_picks(all scored ids)`. Page `picks/{id}` for played videos (played true, score, reason).

### 6. Tidy and update the page
- Delete page `videos/`/`channels/` with decision `blocked` or `ok`, and `picks/`, older than 14 days.
  Never touch `pending`/`unblock`.
- `meta/current`: week = today, summary 1–2 sentences (new videos judged, what was blocked, videos
  played, backlog left, anything not done and why).

## Report
Short, in the reply language: videos judged; blocked (channels and videos by name); unblocked; good
videos played; backlog left; errors; link to the review page. Never send email or messages.
Approval run (app), same shape: approved (number, channels); withdrawn with reasons; not approved (number, main
reasons); re-check result; what the parent has to decide; link to the review page, which holds the full lists.
