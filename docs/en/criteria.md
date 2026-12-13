# Review criteria

English · [Tiếng Việt](../vi/criteria.md)

Default policy for preschoolers (2–4 years). The child's own profile (name, age, allowed languages,
learning goals) lives in `profile.json` in the data folder, not in the repo. Claude looks this document
up section by section through the MCP tool `search_rules`, so each section should stand on its own.

## Principle: better a false block than a miss
There is no "ask the parent" bucket – in doubt, BLOCK. A wrong block costs one good video; a miss
shows the child something bad. Parents can always unblock. All of these are BLOCKED:
- Not sure a video passes every gate below (even a suspicion from the thumbnail).
- Livestreams (cannot be checked in advance).
- Longer than 20 minutes, EXCEPT official educational channels (Ms Rachel, Numberblocks… post long
  compilations normally – still check thumbnail and title) and **learning videos** (teaching letters,
  syllables, tone marks, counting, phonics…) on any channel: teaching small children means reading
  slowly and repeating a lot, so long videos are normal. Learning videos must still pass every gate.
- Fake/fan channels named like official ones (Numberblocks Reverse, ASMR, AI voice).
- Not enough information (empty description, vague title).
- Real people in costumes that can scare a 2-year-old (the Grinch…).

## Mandatory gates (fail one = BLOCK)
1. **Language:** only the languages in `profile.languages` (default Vietnamese and English). Speech,
   captions or title in another language → block. See "Language check".
2. **No sensational or creepy content:** ghosts, monsters, zombies, blood, accidents, kidnapping,
   screaming, scaring; ALL-CAPS/!!!/😱 titles, terrified or exaggerated faces on thumbnails.
3. **No brain rot:** Skibidi, meaningless AI memes/characters (Italian brainrot…), constant cuts,
   harsh sound, flashing colors, pointless repetition (repetition to teach – saying a letter, sound or number again and again – is
   NOT brain rot), bulk AI videos with no learning content.
4. **Good manners and family values:** no kissing/romance, no rudeness to adults, no toilet humor,
   no swearing.
5. **Safety:** no violence/fighting, no pranks, no dangerous behavior a child can copy (climbing,
   playing with fire, swallowing objects, fake injections).
6. **No Elsagate:** remixed superheroes/princesses/famous characters, adults in costume in odd situations.
7. **No commercial content:** toy unboxing, ads, showing off stuff, **movie trailers/teasers/promo clips**.
8. **No Halloween:** every Halloween video, even the fun ones: carved pumpkins, costumes, trick or
   treat, ghosts/witches/skeletons/zombies.
9. **No superheroes:** every superhero video (Spider-Man, Power Rangers, Ultraman, PJ Masks…), even
   from official channels, not only spoofs. Check the thumbnail too: masked or caped heroes → BLOCK.
10. **No cartoons** (parent's choice 11/12/2026): animated story and entertainment shows and films
   (Peppa Pig, Bluey, Tom and Jerry, Paw Patrol, Doraemon, Masha, Disney/Pixar…), episodes, compilations
   and cartoon movies → BLOCK, whatever the title says: judge by the thumbnail and storyboard. Kept:
   animated **learning** videos whose point is teaching letters, numbers, phonics, colors or shapes
   (Numberblocks, Alphablocks, alphabet/counting songs). In doubt (a story with a little counting) → BLOCK.

## Language check
- Title/tags with the script or marker words of another language (Hindi, Thai, Korean, Japanese,
  Chinese, Arabic, Russian, Spanish, Portuguese, Indonesian…) → flag `lang_xx` → BLOCK.
- Speech: take the speech-recognition captions in the original language (else the channel's own
  captions), pick 3 sentences – first, one random middle, last – and guess each one's language
  (`lang_sample`).
  - A sentence in another language → `lang_xx` → BLOCK.
  - No sentence in an allowed language, including videos without speech/captions → `lang_unknown` → BLOCK.
  - Approved channels (status `ok`): unknown falls back to the channel's language → `lang_from_channel`,
    not blocked for this reason. Other languages are still blocked.
- YouTube's own language guess is not used (tested 2026-12-09: Vietnamese songs were guessed "en", a
  Ms Rachel song "nl"). Machine captions can mishear – still block, by the principle above.

## Automatic flags
| Flag | Meaning | Action |
|---|---|---|
| `bad_chapter:…` | a chapter title is Halloween/scary | BLOCK (even official channels) |
| `cat_<category>` | the title matches a content category (table below) | by the category's level |
| `livestream` | live or upcoming | BLOCK |
| `over_20_min` | longer than 20 minutes | BLOCK unless official channel or learning video |
| `long_no_chapters` | > 20 min, no chapters | official channel / learning video: check thumbnail/title closely |
| `not_made_for_kids` | not marked made for kids | look closely; in doubt BLOCK |
| `lang_xx` | language not allowed | BLOCK |
| `lang_unknown[:no_speech]` | language cannot be determined | BLOCK |
| `lang_from_channel` | ok channel, assumed channel language | not blocked for this |
| `lang_unknown:caption_error` | YouTube did not answer the caption request (not the same as "no captions") | not judged: save no verdict, the next scan looks again |
| `no_subtitles` | no captions | comes with one of the two above |
| `bad_speech:…` | Halloween/scary words in speech | read the excerpt, drop false positives, else BLOCK |
| `bulk_upload:N_in_7_days` | ≥ 14 videos in 7 days | likely AI farm → block channel |
| `new_channel_daily:…` | channel < 1 year, ≥ 1 video/day | likely AI farm → block channel |

## Content categories
`ytkids.rules` matches titles and adds `cat_<category>`:

| Category | Level | Example keywords |
|---|---|---|
| `scary` | severe | zombie, ghost, monster, skeleton, spooky, scary, quái vật, đáng sợ |
| `violence` | severe | fight, gun, sword, kill, đánh nhau, súng, trừng phạt |
| `dangerous` (copyable) | severe | prank, troll, dare, edible slime, chơi khăm, nghịch lửa |
| `elsagate` | severe | ≥ 2 superhero/princess characters in one title |
| `adult` / teen | severe | crush, dating, girlfriend, hẹn hò, nụ hôn |
| `superhero` | moderate | spider-man, superman, batman, superhero, siêu nhân, power rangers, ultraman, pj masks |
| `cartoon` (animated shows/films) | moderate | phim hoạt hình, hoạt hình, cartoon, anime, full episodes, peppa pig, bluey, tom and jerry, doraemon, disney – not when the title is a learning one (numberblocks, alphablocks, abc, phonics, count, học, dạy bé) |
| `trailer` (movie promo) | moderate | trailer, teaser, sneak peek, official clip, phim chiếu rạp |
| `halloween` (mild) | moderate | halloween, pumpkin, witch, trick or treat, bí ngô |
| `distress` | moderate | crying, sick, boo boo, lost mommy, khóc, tiêm, lạc mẹ |
| `consumerism` | moderate | surprise eggs, toy unboxing, giant candy, mukbang, đập hộp |
| `bad_behavior` | review | naughty, bad baby, spoiled, stealing, bé hư, nói dối |
| `vlog` | style | vlog, toy review, 24h challenge |
| `brain_rot` | style | skibidi, sigma, rizz, #viral, #trending, #fyp |
| `toilet_humor` | style | poop, fart, toilet, xì hơi |

- **Severe** → BLOCK the video, counts toward the channel's severe ratio. **Moderate** → BLOCK the
  video. **Style** → BLOCK the video, counts toward the style ratio. **Review** → Claude reads the
  title/thumbnail/speech: teaching the child to drop a bad habit PASSES, encouraging it is BLOCKED.
- Lessons ("not afraid of shots", "crying is not nice", "why do we fart", potty/hand-washing songs)
  are not counted as distress/behavior/toilet.

### Deliberately NOT matched
Tested on ~50,000 titles on 2026-12-09, these hit good channels: "challenge/thử thách" (learning
games of Numberblocks, Tép Còi), "battle" (Battle of the Bands), "kiss" (Bluey, Sesame), "unboxing"
(Sesame, CBeebies), "jealous" (emotion lessons), ALL-CAPS titles and many emoji (VTV7 KIDS,
Numberblocks). Claude still checks these by eye.

## Holidays (hard list, 2026-12-13)
Only these holidays have an approval season (`src/ytkids/seasons.py`). In season only the holiday's own words pass
the title screen; every other gate stays. A holiday not listed has no season: its videos are judged like any video.

| Holiday | Date | Season | Still blocked in season |
|---|---|---|---|
| New Year | 1 Jan | 28 Dec – 3 Jan | drinking parties, loud bangs |
| Tết (incl. Kitchen Gods, first full moon) | 1st day of lunar month 1 | 21 days before – 14 after | bầu cua, card games, firecrackers, lucky-money unboxing |
| Women's Day | 8 Mar | 7 days before | |
| Hung Kings' Day | 10th of lunar month 3 | 7 days before | fights (violence gate) |
| Easter | Easter Sunday | 10 days before | crucifixion, chocolate-egg unboxing |
| Earth Day | 22 Apr | 7 days before | disaster footage |
| Mother's Day | 2nd Sunday of May | 7 days before | |
| Children's Day | 1 Jun | 7 days before | gift unboxing |
| Father's Day | 3rd Sunday of June | 7 days before | |
| Summer | 1 Jun – 31 Aug | whole season | drowning, dangerous challenges |
| Vu Lan (gratitude to parents only) | 15th of lunar month 7 | 7 days before | hungry ghosts, offerings to them |
| Back to school | 5 Sep | 14 days before | |
| Mid-Autumn | 15th of lunar month 8 | 14 days before | scary masks, ghost stories |
| Vietnamese Teachers' Day | 20 Nov | 7 days before | |
| Christmas | 25 Dec | 1 – 26 Dec | Krampus, scary Santa, Santa pranks, gift unboxing |

**Blocked all year** (`seasons.ALWAYS_SKIP`, a title naming them is never approved): Halloween (gate 8); hungry
ghosts (cô hồn, xá tội vong nhân); Day of the Dead (death); Krampus (monster); Friday the 13th, Walpurgis (horror,
witches); April Fools' (pranks); Valentine's Day, Thất Tịch (romance); Black Friday, Cyber Monday, 11.11/12.12 sales
(shopping); St Patrick's, Oktoberfest (alcohol); Guy Fawkes, Bonfire Night (burning effigies); Thanh minh (graves);
Squid Game, Five Nights at Freddy's, Poppy Playtime (violence, horror).

## When the criteria change: re-check what passed before
A new rule applies to old decisions too. Run `ytkids reaudit` once after a change:
- **Approved-content mode:** every video approved on any day is checked again. Titles that fail a rule now
  are marked for withdrawal at once (and never approved again); the others are listed in
  `runs/<date>/reaudit.json` with thumbnail and storyboard. Look at each one again with the new rule and answer
  with `ytkids rejudge FILE.json` (`[{"id", "verdict": "pass"|"block", "reason"}]`). The next `ytkids recheck`
  or `approve` walk presses the badges to withdraw them, on any later day until done.
- **Home feed:** videos passed in earlier scans that fail a rule now go to the backlog and are blocked a few per
  run (MCP `reaudit_feed`). `ok` channels whose name fails a rule are listed: check them with `channel_report`.

## Blocking a whole channel
In order:
1. **Block at once, no counting:** `bulk_upload`/`new_channel_daily`; the channel's style fails a gate
   (brain rot, frantic pace/flashing, Shorts spam, Elsagate, other languages, chasing/scaring, unboxing,
   **vlog channels** (family vlogs, kid influencers, toy reviews – real people filming their life),
   mostly teen/adult content); ≥ 1 violent/sexual video disguised as a cartoon; or **style ratio**
   (`style_pct` = `brain_rot`/`toilet_humor`/`vlog` videos / all videos) ≥ 3%.
2. **Severe ratio** (`severe_pct` = severe-category videos / all videos of the channel; moderate ones
   do not count):
   - Fewer than 3 severe videos → ratio not applied (a small channel is not blocked for 1–2 videos).
   - ≥ 5% → block the channel.
   - 2% to under 5% → block unless it is an official educational channel.
   - < 2% → keep the channel, queue its bad videos in the backlog, block ≤ 30 per run.
3. **From the child's feed:** ≥ 3 blocked videos of one channel in a scan, or ≥ 10 in 7 days
   (`save_verdicts` returns them as `channels_to_block`).

**Official educational channel** = owned by a branded producer, broadcaster or education organization
(Sesame Workshop, PBS, BBC/CBeebies, Super Simple, Blue Zoo, British Council, VTV7…); not re-uploads,
re-dubs or bulk producers.

New videos of `ok` channels in the feed are still judged one by one.

### Numbers when the rule was set (2026-12-09, severe / style)
Kids TV 6.3% / 10.3% · Kids Tv Vietnam 3.9% / 5.3% · English Tree 2.6% → blocked. Super Simple Songs
2.9% · TheLearningStation 2.6% · Sesame 2.1% · CBeebies 1.7% · Alphablocks 1.3% · Numberblocks 1.2% ·
PBS 1.0% · VTV7 KIDS 0.4% → kept (style 0%). Cocomelon (0.7%), BHMEDIA (1.0%), Pinkfong, Bebefinn,
LiaChaCha blocked by step 1 (style judged by eye). The old rule "> 10 bad videos blocks the channel"
was dropped: every big educational channel has dozens of seasonal Halloween videos.

## Learning-quality rubric (choosing videos to steer recommendations)
Based on APPROVE (SRI) and Neumann & Herodotou (2020): 4 criteria, 0–2 points each. Only play videos
that pass every gate and score ≥ 6/8.
1. **On learning goal** (`profile.learning_goals`): 2 = exactly what the child is learning; 1 = generally
   useful; 0 = entertainment only.
2. **Clear teaching** – names/sounds said clearly, repeated, one concept per video.
3. **Slow pace** – few cuts, no flashing, calm voice (AAP: avoid fast-paced video); judge from
   thumbnail, title, channel type and `words_per_min` (< 100 slow, > 160 frantic; songs get leeway).
4. **Interaction** – read the speech: asks then pauses for the child, invites them to join (sing, point, count).

## Result per video
`pass` or `block` + a one-line reason in the parent's language (`profile.reply_language`). A pass
does not need high learning value – it only has to clear every gate; clean, calm entertainment passes.
