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
