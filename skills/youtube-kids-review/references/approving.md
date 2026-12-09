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
   The code enforces it: only videos passed to `ytkids accept` can be approved. In doubt → leave it out.
4. **Never change the content level or other account settings.** Do not touch "Approved content only" ↔
   "Preschool", history, or the profile.
5. Approve what is good, not what fills a target. Never lower the bar to reach a number.

## How
Needs `YTKIDS_ADB` (path to adb) and, for BlueStacks Desktop, `YTKIDS_ADB_PORT=5038`.
1. `ytkids index` (once, then when trusted channels change): titles of all trusted channels, from the API or,
   when its daily quota is used up, from yt-dlp.
2. `ytkids approve N`: walks the tabs, then the pages of trusted channels. It approves what is already judged and
   notes every other tile as pending. Nothing unjudged is approved.
3. `ytkids review-tiles`: finds the pending tiles on YouTube (title and length), rejects blocked channels, bad
   titles, foreign languages and videos without captions, and lists the rest in `runs/<date>/approve_review.json`.
4. Read each survivor: captions, description, thumbnail, and for cartoons the storyboard (yt-dlp formats `sb*`,
   a contact sheet of the whole video). Then `ytkids accept ID…`; the ones left out are remembered as blocked.
5. `ytkids approve N` again: judged tiles turn up again in the tabs or on their channel page and are approved.
6. Found a mistake? Put the title in `"withdraw"` in `runs/<date>/approve_cache.json`; the next walk undoes it.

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

## Known problems
- Search can answer "No videos found" for everything (seen 10/12/2026 in BlueStacks, while the browse
  tabs still loaded). Use the tabs and channel pages instead.
- Not every video is on YouTube Kids; a missing one is not an error.
- `input text` cannot type emoji or non-Latin text; search a distinctive ASCII part of the title.
