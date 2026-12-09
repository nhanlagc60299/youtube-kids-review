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
3. **Vet before you approve.** A video may be approved only after it passed `review_feed` /
   `promotion_candidates` and the gates in `search_rules("gates")`. The app's own browse tabs
   (Learning, Explore…) are YouTube's mix: approve from there only a video you can name and have vetted.
4. **Never change the content level or other account settings.** Do not touch "Approved content only" ↔
   "Preschool", history, or the profile.
5. Do not approve more than ~20 videos per run; record each with `record_picks`.

## How (text first, screenshots only when the text is empty)
Use the ADB UI dump instead of screenshots – it costs a fraction of the tokens:
`adb shell uiautomator dump /sdcard/ui.xml`, pull it, read `text` / `content-desc`.
Useful labels: `Approve video` (the "+" on a tile), `Approve collection` (**do not press**),
`Search`, `Learning`, `Explore`, `Approve content menu`, `Parent approval mode`.
1. Open the **Search** tab, tap the field, `input text` the title (spaces as `%s`), Enter.
2. Match the result by title **and** channel; tap its `Approve video` only when both match.
3. Re-read the screen and confirm the tile now shows as approved. Then `record_picks`.
4. Delete `/sdcard/ui.xml` and `/sdcard/s.png` when done.

## Lessons (10/12/2026, first real run)
- **The feed reshuffles on every open.** A list of "videos to approve" made earlier is useless; vet the tiles
  on screen and approve them in the same pass (`ytkids approve N` does exactly that).
- **Tiles show a title and a length only** – no channel, no id. Resolve each tile with a `yt-dlp` search
  (no API quota), matching title start and duration, then run `review_feed` on the id.
- **The yield is low**: of ~70 tiles collected only ~40% survived the title screen and ~20% the full vet
  (long toy videos, Halloween, brand-new mass channels, no-speech clips). Plan for it; never fill a quota
  with unvetted tiles.
- Browse tabs offer a few dozen tiles per round. A target of 100 needs many rounds, or a working Search.
- Approved tiles turn pink with "Video Approved"; check this label instead of trusting the tap.

## Known problems
- Search can answer "No videos found" for everything (seen 10/12/2026 in BlueStacks, while the browse
  tabs still loaded). Retry once; if it persists, stop and report – do not approve unvetted tiles instead.
- Not every video is on YouTube Kids; a missing one is not an error.
- `input text` cannot type emoji or non-Latin text; search a distinctive ASCII part of the title.
