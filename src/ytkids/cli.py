"""Command line for the same workflow, without MCP (cron, debugging, contributors).

  ytkids init                      create the data folder from examples/
  ytkids feed FILE_OR_IDS…         pre-check home-feed videos (ids separated by spaces) -> runs/<date>/feed.json
  ytkids candidates [N]            promotion candidates, N per promote channel
  ytkids scan UC…                  scan all uploads of channels, print ratios and bad titles
  ytkids resolve @handle…          channel id from a handle
  ytkids title "some title"        categories of a title (try keywords quickly)
  ytkids rules "query"             search the policy
  ytkids index                     vet the uploads of all ok channels on the web (run before approve)
  ytkids approve [N]               approve up to N web-vetted videos in the Android app, one by one
  ytkids review-tiles              look up the app's other tiles on YouTube and list those worth judging
                                   (captions, flags, storyboard sheets to look at)
  ytkids judge FILE.json           the verdicts: [{"id", "verdict": "pass"|"block", "reason"}] (then approve again)
  ytkids undo ID REASON…           an approval was wrong (any day): the next approve/recheck withdraws it in the app
  ytkids reaudit [--no-sheets]     the criteria changed: re-check every earlier approval (and passed feed videos);
                                   rule failures are withdrawn, the rest listed with storyboards to look at again
  ytkids rejudge FILE.json         verdicts on that list: [{"id", "verdict": "pass"|"block", "reason"}]
  ytkids recheck                   go through the app's preview without approving: which approvals are still there
  ytkids report [DIR]              write DIR/approvals.json for the review page (every approval run, with reasons)
  ytkids ledger                    bring approved.json (the family's own list: core + seasonal) up to date, show counts
  ytkids restore [N]               the app lost approvals (recheck said so): approve the missing ones again, no new judging
  ytkids backup [DIR]              snapshot the decisions to <data>/backups and DIR (or profile.backup_dir, e.g. a
                                   Google Drive folder); a git repository there (keep it private) is also pushed
  ytkids backup-restore DIR        copy a backup back into the data folder (never over newer files)
  ytkids seasons                   holidays open now or within 4 weeks
  ytkids seasonal SEASON           find videos about an open season on trusted channels -> review-tiles, then judge
                                   with "season": SEASON (seasonal list: withdrawn when the season ends)
"""
import json
import shutil
import sys
from pathlib import Path

from . import approve, config, ledger, policy, review, seasons, youtube
from .rules import categories


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    cmd, rest = (args[0], args[1:]) if args else ("help", [])
    out = lambda obj: print(json.dumps(obj, ensure_ascii=False, indent=1))
    if cmd == "init":
        config.DATA.mkdir(parents=True, exist_ok=True)
        for name in ("profile.json", "channels.json"):
            if not (config.DATA / name).exists():
                shutil.copy(config.asset("examples") / name, config.DATA / name)
        print(f"Data folder: {config.DATA} – edit profile.json, then put your API key in {config.KEY_FILE}")
    elif cmd == "feed":
        ids = Path(rest[0]).read_text().split() if len(rest) == 1 and Path(rest[0]).exists() else rest
        r = review.review_feed(ids)
        print(f'{len(r["videos"])} new videos, {len(r["new_channels"])} new channels, '
              f'{r["already_judged"]} already judged, {len(r["deferred"])} deferred -> {config.run_dir() / "feed.json"}')
    elif cmd == "candidates":
        r = review.candidates(int(rest[0]) if rest else 4)
        print(f"{len(r)} candidates -> {config.run_dir() / 'candidates.json'}")
    elif cmd == "scan":
        for cid in rest:
            r = review.channel_report(cid, max_bad=10_000)
            print(f'\n## {cid}: {r["videos"]} videos, {r["age_days"]} days old | severe {r["severe_count"]} '
                  f'({r["severe_pct"]}%) | style {r["style_count"]} ({r["style_pct"]}%) | {r["by_category"]} {r["flags"]}')
            for b in r["bad"]:
                print(f'- [{", ".join(b["categories"]) or "halloween"}] {b["title"]}  https://youtu.be/{b["id"]}')
    elif cmd == "resolve":
        out({h: youtube.resolve(h) for h in rest})
    elif cmd == "title":
        out(categories(" ".join(rest)))
    elif cmd == "rules":
        for m in policy.search(" ".join(rest))["matches"]:
            print(m["text"], "\n")
    elif cmd == "index":
        print(f"{len(approve.build_index())} distinct titles indexed")
    elif cmd == "review-tiles":
        out([{k: r.get(k) for k in ("id", "channel", "title", "dur", "lang_sample", "sheets")} for r in approve.review_tiles()])
    elif cmd == "judge":
        out(approve.judge(json.loads(Path(rest[0]).read_text())))
    elif cmd == "undo":
        print("to withdraw:", approve.undo(rest[0], " ".join(rest[1:]) or sys.exit("undo needs a reason")))
    elif cmd == "reaudit":
        feed = review.reaudit_feed()
        print(f'home feed: {feed["added"]} passed videos fail the criteria now -> backlog; '
              f'ok channels to check again: {[c["name"] for c in feed["channels"]]}')
        r = approve.reaudit(sheets="--no-sheets" not in rest)
        out([{k: v.get(k) for k in ("id", "channel", "title", "reason")} for v in r["withdraw"]])
        print(f'-> {config.run_dir() / "reaudit.json"}: "rejudge" lists {len(r["rejudge"])} approvals to look at again')
    elif cmd == "rejudge":
        out(approve.rejudge(json.loads(Path(rest[0]).read_text())))
    elif cmd == "recheck":
        st = approve.check_preview()
        if st["withdraw"]:  # not in the preview: look for them in the tabs and on their channel pages
            st = approve.run(0, per_channel=0)
        print(f'{len(st["confirmed"])} of {st["approved"] + len(st["earlier"])} seen again (the rest did not turn up today); lost badge {st["lost"]}; '
              f'not ours {st["foreign"]}; still to withdraw {list(st["withdraw"])}')
        c = ledger.check(st)
        print(f'ledger: {c["seen"]} of {c["expected"]} expected approvals seen in the app')
        if c["cleared"]:
            print("WARNING: the app's approval list looks cleared. Tell the parent, then run `ytkids restore`.")
    elif cmd == "report":
        days, path = approve.report(), Path(rest[0] if rest else "reports") / "approvals.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(days, ensure_ascii=False, indent=1))
        for d in days:
            print(f'{d["date"]}: approved {len(d["approved"])} (seen again {d["confirmed"]}), withdrawn {len(d["withdrawn"])}, '
                  f'left out {len(d["left_out"])}, rejected automatically {sum(d["auto"].values())}')
        print(f"-> {path}")
    elif cmd == "ledger":
        led = ledger.rebuild()
        want = ledger.expected(led)
        print(f'{len(want)} to keep approved now: {sum(v["list"] == "core" for v in want.values())} core, '
              f'{sum(v["list"] == "seasonal" for v in want.values())} seasonal; '
              f'{sum(v["want"] == "withdrawn" for v in led["videos"].values())} withdrawn; last checks {led["checks"][-3:]}')
    elif cmd == "restore":
        missing = len(ledger.expected()) - (ledger.load()["checks"] or [{"seen": 0}])[-1]["seen"]
        st = approve.run(int(rest[0]) if rest else max(missing, 1))
        print(f'approved again {st["approved"]}; run `ytkids recheck` to compare with the ledger')
    elif cmd == "backup":
        print("backed up:", ", ".join(ledger.backup(rest[0] if rest else None)))
    elif cmd == "backup-restore":
        print("restored:", ", ".join(ledger.restore_files(rest[0])) or "nothing (data folder is newer)")
    elif cmd == "seasons":
        out(seasons.upcoming())
    elif cmd == "seasonal":
        print(f"{approve.seasonal_candidates(rest[0])} videos to inspect: run `ytkids review-tiles`, "
              f'then judge them with "season": "{rest[0]}"')
    elif cmd == "approve":
        target = int(rest[0]) if rest else 100
        st = approve.run(target)
        print(f'approved {st["approved"]}; tiles waiting for review-tiles {len(st["pending"])}')
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
