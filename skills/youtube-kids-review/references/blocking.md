# Blocking and unblocking on youtubekids.com (verified 2026-12-08/09)

Claude in Chrome must be signed in to YouTube Kids on the child's profile. Labels below are the
Vietnamese UI (`hl=vi`) with English in brackets; with another `hl` look for the same buttons.

## Block a video or a whole channel
1. Open `https://www.youtubekids.com/watch?v=<id>&hl=<hl>`, wait 4–6 s.
2. "Rất tiếc, không thể phát video này" ("Sorry, this video can't be played") right away → the video is
   not on YouTube Kids (even when madeForKids is true). Nothing to block: record it with
   `not_on_youtube_kids: true`.
3. Otherwise pause (play button, bottom-left of the player), open ⋮ (top-right of the player) →
   "Chặn" (Block).
4. The dialog "Bạn muốn chặn nội dung gì?" (What do you want to block?) changes width with the channel
   name, so element refs shift. Always run `find` in a SEPARATE call first, read the refs of the radio
   "Chỉ chặn video này" (Block only this video) or "Chặn toàn bộ kênh: …" (Block entire channel) and
   the button "Chặn", then click exactly those refs. Never click by coordinates or guessed refs.
5. Reopen the link: it must say "can't be played". Only then call `mark_blocked`.

For a channel, the item id is one of its videos – open it and choose "block entire channel".

## Unblock
The web app has no per-video unblock. Profile settings (lock icon → math check → the child's settings,
may ask for the Google password) only offer "Bỏ chặn video" (Unblock videos – allow all videos).
1. Unblock all. If a password is requested, stop the whole unblock step.
2. Immediately re-block every item from `blocked_items()` except those the parent wants back.
3. `unmark_blocked(ids)` for the parent's picks.

## Not possible on the web
Adding approved videos/channels ("please download the YouTube Kids mobile app") – parents do it in the app.
