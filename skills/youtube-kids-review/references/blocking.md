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

## Fast: many videos (verified 2026-12-12, 259 videos in about 40 minutes)
The same clicks done by a page script; use it for single videos, keep channels on the manual steps.
1. Open one tab on youtubekids.com and store the script once (`javascript_tool`; it survives page loads):
   ```js
   localStorage.ytb="const id=location.search.match(/v=([^&]+)/)?.[1];const s=ms=>new Promise(r=>setTimeout(r,ms));const vis=e=>e&&e.getBoundingClientRect().width>0;let st='timeout';for(let i=0;i<20;i++){await s(500);if(/không thể phát/i.test(document.body.innerText)){st='cannot_play';break}if(vis(document.querySelector('#player-3dot-button'))){st='ready';break}}if(st==='ready'){document.querySelector('video')?.pause();document.querySelector('#player-3dot-button').click();await s(800);const m=[...document.querySelectorAll('tp-yt-paper-item')].find(e=>vis(e)&&e.innerText.trim()==='Chặn');if(!m)st='no_menu';else{m.click();await s(1200);const r=[...document.querySelectorAll('tp-yt-paper-radio-button')].find(e=>vis(e)&&e.innerText.trim()==='Chỉ chặn video này');if(!r)st='no_radio';else{r.click();await s(400);const b=[...document.querySelectorAll('tp-yt-paper-button#action-button')].find(e=>vis(e)&&e.textContent.trim()==='Chặn');if(!b||r.getAttribute('aria-checked')!=='true')st='no_button';else{b.click();await s(2000);st='blocked'}}}}return id+':'+st"
   ```
   It needs `hl=vi` (it matches the Vietnamese labels).
2. Per video, in one `browser_batch` of 15 videos: `navigate` to `/watch?v=<id>&hl=vi`, then
   `javascript_tool`: `await new (Object.getPrototypeOf(async()=>{}).constructor)(localStorage.ytb)()`.
   It returns `<id>:blocked`, `<id>:cannot_play` (not on YouTube Kids) or an error state (`no_menu`,
   `no_radio`, `no_button`, `timeout`) – block those by hand. Keep batches at 15: a larger one once lost
   the connection. If that happens, run the batch again; already blocked videos then say `cannot_play`,
   so record those as blocked, not as "not on YouTube Kids".
3. Verify all in one call: load each id in a same-origin iframe (6 at a time) and wait for
   "không thể phát" in `iframe.contentDocument`; a `<video>` with `readyState>0` means it still plays.
   Check one known-good video first so a broken check cannot pass everything.
4. `mark_blocked`, then `localStorage.removeItem('ytb')` and close the tab.

## Unblock
The web app has no per-video unblock. Profile settings (lock icon → math check → the child's settings,
may ask for the Google password) only offer "Bỏ chặn video" (Unblock videos – allow all videos).
1. Unblock all. If a password is requested, stop the whole unblock step.
2. Immediately re-block every item from `blocked_items()` except those the parent wants back.
3. `unmark_blocked(ids)` for the parent's picks.

## Not possible on the web
Adding approved videos/channels ("please download the YouTube Kids mobile app") – parents do it in the app.
