# Approved-content mode

YouTube Kids has two ways to limit what a child sees. The plugin supports both; set `content_mode` in
`profile.json`.

| `content_mode` | YouTube Kids setting | What Claude does |
|---|---|---|
| `preschool` (default) | an age level | scans the home feed, **blocks** bad videos/channels on the website |
| `approved` | "Approved content only" | **approves** vetted videos one by one in the Android app |

Why `approved` is the safer mode: nothing unreviewed can appear, so a missed video cannot reach the child.
The cost is that approving is slower and works only in the app (the website cannot approve).

Safety rules (also in `skills/youtube-kids-review/references/approving.md`):
- the parent signs in and opens the parent area; Claude never types a password, passkey or PIN;
- single videos only – never "Approve collection" or a whole channel;
- a video is approved only after Claude judged its content (captions, pictures); a trusted channel alone is not enough;
- Claude never changes the content level or other account settings.

Each run: `ytkids approve` (walk the app) → `review-tiles` (look unknown videos up on YouTube, fetch captions and
storyboard) → `judge` (pass/block, each with a reason) → `approve` again → `recheck` → `report`. The result appears
on the review page under "Duyệt video trong app": approved, withdrawn and not approved, with reasons.
After the criteria change, `ytkids reaudit` → `rejudge` re-checks every earlier approval; the next walk withdraws
the ones that fail.

Driving the app: run YouTube Kids in an Android emulator (BlueStacks Desktop works) and let Claude read the
screen as text over ADB (`uiautomator dump`), which uses far fewer tokens than screenshots. A mobile
automation MCP such as [mobile-mcp](https://github.com/mobile-next/mobile-mcp) can do the same.

## Two lists: core and seasonal
The app's approval list is not a safe place: changing the content setting, recreating the profile or resetting
the app can clear it. The family's own list is `approved.json` in the data folder; the app only shows it.
- **core**: approved all year.
- **seasonal**: approved only around a holiday of the hard list in `criteria.md` "Holidays" (15: Tết,
  Mid-Autumn, 1 June, 20 November, Christmas, Easter, Vu Lan (gratitude to parents only), back to school, summer…; dates in `src/ytkids/seasons.py`, lunar dates computed
  for UTC+7). When the season ends, the next walk withdraws them; they stay judged good and come back the next
  year without a new judgment. Turn a holiday off with `profile.seasons.off`, e.g. `["christmas"]`.
  Halloween has no season, and the dark side of holidays (hungry ghosts, Krampus, gambling, firecrackers) is
  never approved.

Commands: `ytkids seasons` (open or within 4 weeks) → `ytkids seasonal SEASON` (videos about it on trusted
channels) → `review-tiles` → `judge` with `"season": "SEASON"` on each seasonal pass → `approve`.
In a season only that holiday's own words pass the title screen ("christmas", "santa"); every other gate stays.

## Cleared list, restore and backup
- `ytkids recheck` compares the app's preview with the ledger. If fewer than 20% of the expected approvals
  show up (with 20 or more expected), it prints a warning: tell the parent, then `ytkids restore` approves
  the missing videos again, without judging them again.
- `ytkids backup [DIR]` keeps a daily snapshot in `<data>/backups` (30 days) and copies the decisions to DIR or
  `profile.backup_dir`: the latest files at the top, dated snapshots in `history/` (30 days). Point it at a
  synced cloud folder, e.g. **Google Drive for desktop** on the Mac:
  `"backup_dir": "~/Library/CloudStorage/GoogleDrive-<account>/My Drive/ytkids-backup"` – the Drive app uploads it,
  no extra dependency. (A folder that is a git repository is also committed and pushed: then a **private**
  repository of its own, never this one.) `ytkids backup-restore DIR` copies a backup (that folder or one of its
  `history/` days) back into a new data folder.
