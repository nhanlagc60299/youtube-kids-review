# Approved-content mode (parent approval) – Android app

Used when `profile.content_mode` is `"approved"`: the child sees only what the parent approved, so there is
nothing to block. Claude's job changes from blocking to **approving, one vetted video at a time**.
The YouTube Kids website cannot approve; the Android app can. Run it in an Android emulator
(BlueStacks Desktop on Mac/Windows, driven over ADB – see the `bluestacks-desktop` skill if present).

## Rules (safety first)
1. **The parent opens the parent area.** Sign-in, password, passkey and the parent PIN are the parent's.
   Never type them. Ask the parent to switch the app to "Parent approval mode", then continue.
2. **Approve single videos only.** Never press "Approve collection" or approve a whole channel: one tap
   would allow 5–15 channels, or every future video of a channel, that were never reviewed.
3. **Judge the content before you approve.** A clean title, clean captions and a trusted channel are not enough:
   Claude must have read the captions and looked at the thumbnail or storyboard of every approved video.
   The code enforces it: only videos passed by `ytkids judge` can be approved. In doubt → leave it out.
4. **Never change the content level or other account settings.** Do not touch "Approved content only" ↔
   "Preschool", history, or the profile.
5. Approve what is good, not what fills a target. Never lower the bar to reach a number.

## How
Needs `YTKIDS_ADB` (path to adb) and, for BlueStacks Desktop, `YTKIDS_ADB_PORT=5038`.
1. `ytkids index` (once, then when trusted channels change): titles of all trusted channels, from the API or,
   when its daily quota is used up, from yt-dlp.
2. `ytkids approve N`: one walk through the tabs, opening the pages of trusted channels on the way. It approves what is already judged and
   notes every other tile as pending. Nothing unjudged is approved.
3. `ytkids review-tiles`: finds the pending tiles on YouTube (title and length), rejects blocked channels, bad
   titles, foreign languages and videos without captions (songs of trusted channels may have none: then the
   pictures and any lyrics on screen decide) or without storyboard, and lists the rest with captions in
   `runs/<date>/approve_review.json` and storyboard sheets (`sheets`: 25 frames per picture, whole video).
   Do this as soon as unknown tiles show up; don't wait for a pile. "error …" means YouTube did not answer:
   those tiles are inspected again the next time you run it, nothing is decided about them.
4. Judge each survivor: read title, description and captions, then Read its `sheets`. No sheets → block;
   the command refuses a pass without them.
   Write the verdicts to a file, `[{"id", "verdict": "pass"|"block", "reason"}]`, and run `ytkids judge FILE`.
   The reason is one short line in `reply_language` saying what you saw ("cảnh cháy làng", "đếm 1–10, nhịp chậm");
   the command refuses a verdict without one, because the parent will ask why. Videos you leave out of the file
   stay open. "block" here means "not approved": nothing is blocked on YouTube Kids, and it does not count
   towards blocking the channel.
5. `ytkids approve N` again: judged tiles turn up again in the tabs or on their channel page and are approved.
6. Found a mistake? `ytkids undo ID REASON` (an approval of any day); the next walk withdraws it.
   The criteria changed (e.g. no cartoons, 11/12/2026)? `ytkids reaudit` once: titles that fail now are marked for
   withdrawal; Read the `sheets` of every video in `runs/<date>/reaudit.json` → `rejudge`, judge it by the
   current criteria (cartoon story/entertainment shows → block, animated learning videos pass) and run
   `ytkids rejudge FILE`. Then `ytkids recheck` withdraws them; what it could not reach stays on the list
   ("still to withdraw") for the next walk.
7. `ytkids recheck`: goes through the app's own preview (menu > Preview: exactly what the child can watch, ~190 videos
   in 3–5 minutes), withdraws there, and walks the tabs only for withdrawals it did not find. It records which approvals are still there, which were
   lost, and which approved tiles are not ours (`foreign`: the parent, or a channel approved whole – tell them).
8. Report – always, also when the target was not reached (next section).
9. After `recheck` read the `ledger:` line. "WARNING: … looks cleared" → tell the parent the app lost its approval
   list, then `ytkids restore` (approves the ledger's videos again, no new judging) and `ytkids recheck`.
   End every run with `ytkids backup` (to `profile.backup_dir`, a Google Drive for desktop folder: the decisions
   leave the machine; see docs/en/approval-mode.md).

## Seasons (core and seasonal lists)
`approved.json` in the data folder is the family's list; the app only shows it. Core videos stay all year;
seasonal ones only around their holiday and are withdrawn after it (they stay judged good for next year).
- Run `ytkids seasons` at the start of a run. A season open or opening within 4 weeks with few seasonal
  approvals → `ytkids seasonal SEASON`, then `review-tiles` as usual.
- When judging a video about that holiday, add `"season": "SEASON"` to its verdict. A song about snow that fits
  all winter is still seasonal; a counting video that only shows a lantern once is core (no season).
- Same bar as always. In season only the holiday's own words pass the title screen. Christmas: songs, snowmen,
  decorations, sharing – no scary Santa, Krampus, gift hauls or unboxing. Vu Lan: gratitude to parents only –
  hungry ghosts (cô hồn) and offerings to them are never approved. Tết: no gambling (bầu cua, cards) or
  firecrackers. Halloween has no season.

## Report
Same template every time: the parent's review page. Never write a report file by hand.
1. `ytkids report DIR` writes `DIR/approvals.json` (DIR inside the session's working folder, or it cannot be
   published; default `reports/`, ignored by git – it is family data, never commit it): every run with counts, approved videos by channel, withdrawn
   and left-out videos with their reasons, and automatic rejections by group.
2. Publish `review-page/index.html` and `approvals.json` (both, as those names) to `profile.review_page.artifact_slug`
   with publish_files; get_artifact gives `base_version`. Skip if the profile has no review page.
3. `meta/current`: week = today, summary 1–2 sentences: approved, withdrawn, what the parent has to decide.
4. Answer in the chat as in SKILL.md "Report", with the numbers from `ytkids report`. Say "not approved", not "blocked".

The app is read as text (`uiautomator dump`), a fraction of the tokens of a screenshot.

## Lessons (10/12/2026, first 100 videos)
- **Tap only a label read from the current screen.** The layout reflows between window and fullscreen; taps at
  fixed or scaled positions opened videos instead. Read the screen again after every tap.
- **"0% bad" channels can carry bad shows.** A channel trusted for one cartoon also had a fighting series with
  harmless titles and captions. Four episodes were approved and had to be withdrawn. Hence rule 3.
- **Compare whole titles.** Series share their first 40 characters; a cut key matched the wrong episode.
- **Tiles show a title and a length only**, no channel and no id.
- **The tabs run dry at about 300 videos**, and may be replaced by one mixed list; pulling it down loads a new
  batch. Channel pages are the real supply: tile → video → channel picture. "Approve channel" sits right next to
  the channel picture: never press it.
- A channel page keeps "Home" selected; check for the channel title before assuming the browse screen.
- Storyboards settle what captions cannot (dark scenes, fights, songs without captions).
- Count an approval only when the tile says "Video Approved".
- **No answer is not "no captions".** YouTube refuses caption files (HTTP 429) after ~40 of them, for hours,
  also with a gap between them (tried 4 s on 11/12/2026). Plan on ~40 new videos per run; if review-tiles still reports "error", wait, don't loop.
- **Tapping the chosen tab unselects it** and shows "All": whole tabs were skipped that way. Check `selected`.
- **Never open links in the app** (`am start … kids.youtube.com/watch`): in approval mode a video link only leads
  to the home page, and the `youtubekids.com` form closed the app, so the parent had to open approval mode again.
- Judging by pictures pays off: a re-check of 83 approvals made without storyboards withdrew 5.

## Known problems
- Search can answer "No videos found" for everything (seen 10/12/2026 in BlueStacks, while the browse
  tabs still loaded). Use the tabs and channel pages instead.
- Not every video is on YouTube Kids; a missing one is not an error.
- `input text` cannot type emoji or non-Latin text; search a distinctive ASCII part of the title.
- **The app can fall back to the child's list** while the banner still says "Parent approval mode": no tabs, no "+".
  Menu > Preview, then Add more, brings the tabs back without the parent (`open_tab` does this). Never press Done.
  Search in approval mode found nothing, not even approved videos.
