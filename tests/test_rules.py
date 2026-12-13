import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ytkids import approve, config, policy, review, transcript
from ytkids.language import lang_check, sentence_lang, sentences
from ytkids.rules import BAD_TITLE, categories, chapters, flags, risk_stats
from ytkids.transcript import parse_cues
from ytkids.youtube import seconds, volume_flags


def video(duration="PT3M", kids=True, **snippet):
    return {"contentDetails": {"duration": duration}, "status": {"madeForKids": kids}, "snippet": snippet}


class Rules(unittest.TestCase):
    def test_seconds(self):
        for iso, s in (("PT1H2M3S", 3723), ("PT45S", 45), ("P1DT1M", 86460), ("", 0)):
            self.assertEqual(seconds(iso), s)

    def test_flags(self):
        self.assertEqual(flags(video("PT25M", False, defaultAudioLanguage="es-419")),
                         ["long_no_chapters", "over_20_min", "not_made_for_kids", "lang_es"])
        self.assertEqual(flags(video(defaultAudioLanguage="vi", defaultLanguage="en-US")), [])
        self.assertEqual(flags(video("P0D", liveBroadcastContent="live")), ["livestream"])

    def test_title_languages(self):
        for title, code in (("बच्चों के गाने ABC", "hi"), ("เพลงเด็ก", "th"), ("동요 상어가족", "ko"),
                            ("こどものうた", "ja"), ("儿歌", "zh"), ("Canciones Infantiles | Pinkfong", "es"),
                            ("Músicas Infantis", "pt"), ("Lagu Anak", "id")):
            self.assertIn(f"lang_{code}", flags(video(title=title)), title)
        for title in ("Bé Học Đếm Số Từ 1 Đến 10", "Baby Shark Dance | Sing and Dance!", "Chú Ếch Con"):
            self.assertEqual(flags(video(title=title)), [], title)

    def test_chapters(self):
        desc = "Songs:\n0:00 Hello Song\n2:15 - Five Little Pumpkins Halloween\n1:02:03 Goodbye\nhttps://x.y/z"
        self.assertEqual(chapters(desc), [("0:00", "Hello Song"), ("2:15", "Five Little Pumpkins Halloween"),
                                          ("1:02:03", "Goodbye")])
        self.assertEqual(flags(video("PT45M", defaultAudioLanguage="en", description=desc)),
                         ["bad_chapter:2:15 Five Little Pumpkins Halloween", "over_20_min"])

    def test_bad_title(self):
        for t in ("Top 20 Halloween Songs", "Gia đình Cá Mập Zombie", "Quái vật đáng sợ", "Knock Knock, Trick or Treat?"):
            self.assertTrue(BAD_TITLE.search(t), t)
        for t in ("Learn Colors with Ms Rachel", "Bé Học Bảng Chữ Cái Tiếng Việt", "Ham Sandwich Song"):
            self.assertFalse(BAD_TITLE.search(t), t)

    def test_categories(self):
        for t, want in (("Five Little Pumpkins", ["halloween"]), ("Cookie Monster Counts", []),
                        ("Zombie Dance", ["scary"]), ("Bé Hư Ăn Vạ", ["bad_behavior"]),
                        ("Potty Training Toilet Song", []), ("Skibidi Toilet #viral", ["brain_rot", "toilet_humor"]),
                        ("Spiderman vs Elsa Hulk", ["superhero", "elsagate"]), ("Hai anh em đánh nhau", ["violence"]),
                        ("Baby is Sick Song", ["distress"]), ("Surprise Eggs Unboxing", ["consumerism"]),
                        ("Bé 🍎🍌🍇🍓🍒 ăn", []), ("SỐ 4: KHÔNG SỢ TIÊM", []), ("Battle of the Bands", []),
                        ("Fun Maths Challenge", []), ("Ham Sandwich", []), ("Trolley", []),
                        ("123 TA CÙNG ĐẾM | SỐ 2", []), ("Bé đánh răng", []), ("Swordfish Song", []), ("Siêu Nhân Gao Tập 5", ["superhero"]),
                        ("PAW Patrol: The Movie | Official Trailer", ["trailer", "cartoon"]), ("Super Why! Full Episode", ["cartoon"]),
                        ("Truck Trailer Song for Kids", []), ("Super Simple Songs", []), ("Vlog đi chơi cùng bố #vlog", ["vlog"]),
                        ("AnAn ToysReview TV", ["vlog"]), ("Chào buổi sáng nào! | Một ngày của Cá Mập con", []), ("Bedtime Routine Song", [])):
            self.assertEqual(categories(t), want, t)

    def test_cartoon(self):
        for t in ("Phim Hoạt Hình Hay Nhất 2026", "Tom and Jerry | Classic Cartoon Compilation", "Peppa Pig Full Episodes",
                  "Heo Peppa - Đi biển", "Bluey | The Pool", "Doraemon Tập Mới", "Masha and the Bear", "Pokémon Journeys",
                  "Mickey Mouse Clubhouse", "Anime cho bé", "Animated Story for Kids"):
            self.assertIn("cartoon", categories(t), t)
        for t in ("Numberblocks - Full Episodes | Learn to Count", "Alphablocks Full Episode", "Bé Học Đếm Số Từ 1 Đến 10",
                  "Hoạt hình dạy bé học chữ cái", "ABC Phonics Song", "Ms Rachel Toddler Learning", "Baby Shark Dance",
                  "Phim tài liệu về động vật", "Old MacDonald Had a Farm", "Bánh xe trên xe buýt"):
            self.assertNotIn("cartoon", categories(t), t)

    def test_risk_stats(self):
        st = risk_stats(["Zombie Dance", "Five Little Pumpkins", "Skibidi dance", "Spooky Ghost"], 100)
        self.assertEqual((st["severe_count"], st["severe_pct"], st["style_count"]), (2, 2.0, 1))

    def test_volume_flags(self):
        self.assertEqual(volume_flags(20, 3000, 900), ["bulk_upload:20_in_7_days"])
        self.assertEqual(volume_flags(2, 100, 300), ["new_channel_daily:300_in_100_days"])
        self.assertEqual(volume_flags(3, 3000, 900), [])


class Language(unittest.TestCase):
    def test_sentence_lang(self):
        for t, want in (("con cá mập đang bơi", "vi"), ("let's count to ten", "en"), ("one two three", "en"),
                        ("vamos a cantar con los niños", "es"), ("ayo kita bernyanyi dengan anak", "id"),
                        ("la la la", None), ("oh oh", None), ("बच्चों", "hi"), ("동요", "ko"),
                        ("ping pong hi-fi surprise it's me", "en")):
            self.assertEqual(sentence_lang(t), want, t)

    def test_sentences_and_check(self):
        self.assertEqual(sentences([">> [music]", "à", "em", "xin chào các bé", "[singing] la", "la"]),
                         ["à em xin chào các bé"])
        self.assertEqual(lang_check(["[Âm nhạc]", "♪"], "x")[1], ["lang_unknown:no_speech"])
        self.assertEqual(lang_check(None, "x")[1], ["lang_unknown:no_speech"])
        self.assertEqual(lang_check(["la la la", "oh oh oh", "na na na"], "x")[1], ["lang_unknown"])
        self.assertEqual(lang_check(["xin chào các bé nhé", "la la la la la la", "hello song for you"], "x")[1], [])
        self.assertEqual(lang_check(["hello everyone how are you today", "vamos a cantar con los niños", "bye bye"],
                                    "x")[1], ["lang_es"])

    def test_parse_cues(self):
        raw = json.dumps({"events": [{"segs": [{"utf8": "con rắn"}, {"utf8": " năm"}]}, {"tStartMs": 1},
                                     {"segs": [{"utf8": "\n[âm nhạc]"}]}]})
        self.assertEqual(parse_cues(raw), ["con rắn năm", "[âm nhạc]"])


class DataFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old, config.DATA = config.DATA, Path(self.tmp.name)

    def tearDown(self):
        config.DATA = self.old
        self.tmp.cleanup()

    def test_blocking_bookkeeping(self):
        config.save("backlog.json", [{"id": "a", "channel": "C", "title": "t", "reason": "r"},
                                     {"id": "b", "channel": "C", "title": "t", "reason": "r"}])
        self.assertEqual(review.backlog_add([{"id": "a", "channel": "C", "title": "t", "reason": "r"}]), 0)
        r = review.mark_blocked([{"id": "a", "kind": "video", "title": "t"},
                                 {"id": "b", "kind": "video", "title": "t", "not_on_youtube_kids": True}])
        self.assertEqual(r, {"blocked_total": 1, "backlog_left": 0})
        self.assertEqual(review.unmark_blocked(["a"]), 1)

    def test_feed_rule(self):
        config.save("channels.json", [{"id": "UC1", "name": "C", "status": "ok"}])
        config.save(f"runs/{config.today()}/feed.json",
                    {"videos": [{"id": str(i), "channelId": "UC1", "channel": "C", "title": "t"} for i in range(3)],
                     "new_channels": []})
        r = review.save_verdicts([{"id": str(i), "verdict": "block", "reason": "x"} for i in range(3)])
        self.assertEqual(r["channels_to_block"], ["UC1"])
        left_out = [{"id": str(i), "verdict": "block", "reason": review.APP + "x"} for i in range(3)]
        self.assertEqual(review.save_verdicts(left_out)["channels_to_block"], [])  # only not approved in the app

    def test_policy_search(self):
        for lang in ("en", "vi"):
            r = policy.search("lang_unknown", lang=lang)
            self.assertTrue(r["matches"] and "lang_unknown" in r["matches"][0]["text"], lang)


if __name__ == "__main__":
    unittest.main()


class Approve(unittest.TestCase):
    XML = ('<hierarchy><node content-desc="Approve video" text="" bounds="[487,25][527,65]"/>'
           '<node content-desc="" text="3:02" bounds="[0,0][1,1]"/><node content-desc="" text="Bé học đếm" bounds="[0,0][1,1]"/>'
           '<node content-desc="Video Approved" text=""/><node text="7:45"/><node text="Boggle Boggle"/>'
           '<node text="Home"/></hierarchy>')

    def test_parse_tiles(self):
        t = approve.parse_tiles(self.XML)
        self.assertEqual([(x["title"], x["dur"], x["approved"]) for x in t],
                         [("Bé học đếm", "3:02", False), ("Boggle Boggle", "7:45", True)])
        self.assertEqual(t[0]["bounds"], [487, 25, 527, 65])

    def test_minutes_and_title_screen(self):
        self.assertAlmostEqual(approve.minutes("1:02:03"), 62.05, 2)
        self.assertEqual(approve.title_screen("Numberblocks One", "40:00"), "longer than 25 minutes")
        self.assertEqual(approve.title_screen("Halloween song", "3:00"), "title")
        self.assertIsNone(approve.title_screen("Dạy bé học con vật", "3:58"))

    def test_judge_and_report(self):
        old = config.DATA
        with tempfile.TemporaryDirectory() as d:
            config.DATA = Path(d)
            try:
                config.save(f"runs/{config.today()}/approve_review.json", {
                    t: {"title": t, "dur": "3:02", "id": i, "channel": "K", "reject": why, "sheets": ["x.webp"]}
                    for t, i, why in (("Good", "g", None), ("Judged bad", "b", None), ("Flagged", "f", "flags x"))})
                with self.assertRaises(ValueError):
                    approve.judge([{"id": "g", "verdict": "pass", "reason": " "}])  # no verdict without a reason
                said = [{"id": i, "verdict": "pass", "reason": "calm"} for i in "gf"]
                self.assertEqual(approve.judge(said), {"pass": 1, "block": 0, "open": 1})  # a hard gate stays shut
                self.assertEqual(approve.judge([{"id": "b", "verdict": "block", "reason": "fight"}])["block"], 1)
                self.assertEqual(approve.rejected_ids(), {"b"})
                index = config.load("approve_index.json", {})
                self.assertEqual(approve.lookup(index, "Good", "3:02"), [182, "g", "reviewed: K"])
                self.assertEqual(set(index), {"good"})
                config.save(f"runs/{config.today()}/approve_cache.json",
                            {"approved": 1, "tiles": {"Good": [True, "approved"], "Old": [False, "withdrawn: spiders"]}})
                day = approve.report()[0]
                self.assertEqual(day["approved"], [{"id": "g", "title": "Good", "channel": "K", "minutes": 3, "reason": "calm"}])
                self.assertEqual([(r["id"], r["reason"]) for r in day["left_out"]], [("b", "fight")])
                self.assertEqual((day["withdrawn"][0]["reason"], day["auto"]), ("spiders", {"other flags": 1}))
                day1 = config.DATA / "runs/2000-01-01"  # approved on an earlier day: undo, recheck and report cover it
                (config.DATA / f"runs/{config.today()}").rename(day1)
                self.assertEqual(approve._load_state("none")["earlier"], {"Good": None})
                self.assertEqual(approve.undo("g", "dark"), "Good")
                now = config.load(f"runs/{config.today()}/approve_cache.json")
                self.assertEqual(now["withdraw"], {"Good": "dark"})
                config.save(f"runs/{config.today()}/approve_cache.json", now | {"tiles": {"Good": [False, "withdrawn: dark"]}})
                self.assertEqual(approve._load_state("none")["earlier"], {})
                self.assertEqual([d["approved"] for d in approve.report()], [[], []])
                self.assertNotIn("good", approve.approvable())
                review.save_verdicts([{"id": "g", "verdict": "pass", "reason": "x"}])
                config.save("approve_index.json", index | {"unjudged": [[60, "u", "Trusted channel"]]})
                self.assertEqual(set(approve.approvable()), {"good"})  # a trusted channel alone is not enough
            finally:
                config.DATA = old

    def test_reaudit(self):
        old = config.DATA
        with tempfile.TemporaryDirectory() as d:
            config.DATA = Path(d)
            try:
                config.save("runs/2026-12-01/approve_cache.json", {"approved": 2, "dur": {"Peppa Pig Full Episodes": "8:00"},
                            "tiles": {"Peppa Pig Full Episodes": [True, "approved"], "Bé học đếm": [True, "approved"],
                                      "Gone": [True, "approved"]}})
                config.save("runs/2026-12-01/approve_review.json", {
                    "Peppa Pig Full Episodes": {"id": "p", "dur": "8:00", "channel": "K"},
                    "Bé học đếm": {"id": "c", "dur": "3:02", "channel": "K"}, "Gone": {"id": "x", "dur": "1:00"}})
                config.save("blocked.json", [{"id": "p", "title": "Peppa Pig Full Episodes"}])  # blocked on the web, still in the app
                config.save("runs/2026-12-02/approve_cache.json", {"approved": 0, "tiles": {"Gone": [False, "withdrawn: dark"]}})
                self.assertEqual({v["id"] for v in approve.approved_videos()}, {"p", "c"})  # "Gone" was withdrawn later
                r = approve.reaudit(sheets=False, log=lambda *_: None)
                self.assertEqual([(v["id"], v["reason"]) for v in r["withdraw"]], [("p", "new criteria: cartoon")])
                self.assertEqual([v["id"] for v in r["rejudge"]], ["c"])
                self.assertIn("p", approve.rejected_ids())  # never approved again
                with self.assertRaises(ValueError):
                    approve.rejudge([{"id": "zzz", "verdict": "block", "reason": "x"}])
                self.assertEqual(approve.rejudge([{"id": "c", "verdict": "block", "reason": "hoạt hình kể chuyện"}]),
                                 {"pass": 0, "block": 1})
                state = approve._load_state(f"runs/{config.today()}/approve_cache.json")
                self.assertEqual(state["withdraw"], {"Peppa Pig Full Episodes": "new criteria: cartoon",
                                                     "Bé học đếm": "hoạt hình kể chuyện"})
                # tomorrow: today's unfinished withdrawals carry over, finished ones do not
                config.save(f"runs/{config.today()}/approve_cache.json",
                            {"approved": 0, "tiles": {"Bé học đếm": [False, "withdrawn: hoạt hình"]},
                             "withdraw": {"Peppa Pig Full Episodes": "new criteria: cartoon"}})
                config.save("runs/9999-01-01/approve_cache.json", {"approved": 0, "tiles": {}})
                state = approve._load_state("runs/9999-01-01/approve_cache.json")
                self.assertEqual(state["withdraw"], {"Peppa Pig Full Episodes": "new criteria: cartoon"})
            finally:
                config.DATA = old

    def test_reaudit_feed(self):
        old = config.DATA
        with tempfile.TemporaryDirectory() as d:
            config.DATA = Path(d)
            try:
                config.save("channels.json", [{"id": "UC1", "name": "Phim Hoạt Hình Hay", "status": "ok"},
                                              {"id": "UC2", "name": "Bé Học Số", "status": "ok"}])
                config.save("runs/2026-12-01/feed_verdicts.json", [
                    {"id": "a", "channel": "C", "title": "Tom and Jerry Cartoon", "verdict": "pass", "reason": ""},
                    {"id": "b", "channel": "C", "title": "Bé học đếm", "verdict": "pass", "reason": ""},
                    {"id": "c", "channel": "C", "title": "Bluey", "verdict": "pass", "reason": review.APP + "x"}])
                r = review.reaudit_feed()
                self.assertEqual(([b["id"] for b in r["backlog"]], r["added"]), (["a"], 1))
                self.assertEqual([c["id"] for c in r["channels"]], ["UC1"])
                self.assertEqual(review.reaudit_feed()["added"], 0)  # already queued
            finally:
                config.DATA = old

    def test_note_badges(self):
        state = {"tiles": {"Bé học đếm": [True, "approved"]}, "earlier": {}}
        approve.note_badges(self.XML, state)
        self.assertEqual((state["confirmed"], state["lost"], state["foreign"]), ([], ["Bé học đếm"], ["Boggle Boggle"]))
        approve.note_badges(self.XML.replace("Approve video", "Video Approved"), state)
        self.assertEqual((state["confirmed"], state["lost"]), (["Bé học đếm"], []))
        approve.note_badges(self.XML, state)  # the same video listed twice, the second tile without its badge
        self.assertEqual((state["confirmed"], state["lost"]), (["Bé học đếm"], []))

    def test_press_matches_length(self):
        tile = '<node content-desc="{}" bounds="[{},284][{},336]"/><node text="{}"/><node text="Ep"/>'
        page = lambda a, b: ("<h>" + tile.format(a, 100, 152, "3:26") + tile.format(b, 568, 620, "9:00")
                             + '<node text="Parent approval mode" bounds="[0,888][1920,928]"/></h>')
        screens, taps = [page("Approve video", "Approve video"), page("Approve video", "Video Approved")], []

        class Fake:
            def tap(self, x, y):
                taps.append(x)
                screens.pop(0)
        state = {"tiles": {}, "approved": 0}
        approve.press(Fake(), lambda: screens[0], state, "Ep", "9:00", "test", lambda *_: None)
        self.assertEqual((taps, state["approved"], state["dur"]), ([594], 1, {"Ep": "9:00"}))

    def test_index_lookup(self):
        self.assertEqual(approve.key("Bé &amp; Mẹ | Học  đếm!"), "bé mẹ học đếm")
        idx = {approve.key("Bé học đếm số 1-10"): [[182, "abc", "Kênh"]]}
        self.assertEqual(approve.lookup(idx, "Bé học đếm số 1-10", "3:03"), [182, "abc", "Kênh"])
        self.assertIsNone(approve.lookup(idx, "Bé học đếm số 1-10", "4:00"))
        self.assertIsNone(approve.lookup(idx, "Khác", "3:02"))
        self.assertTrue(approve.lookup(idx, "Bé học đếm số 1-10", "3:02", "KÊNH"))
        self.assertIsNone(approve.lookup(idx, "Bé học đếm số 1-10", "3:02", "Kênh khác"))  # same title, other channel

    def test_inspect_captions(self):
        info = {"id": "v", "title": "Bài hát", "duration": 180, "channel": "K", "channel_id": "UC1", "formats": [
            {"format_id": "sb0", "width": 160, "fragments": [{"url": "pic"}]}]}
        track = {"automatic_captions": {"vi-orig": [{"ext": "json3", "url": "cap"}]}}

        def look(info, fetch, **kw):
            with mock.patch.object(approve, "video_info", lambda _: info), mock.patch.object(approve, "fetch", fetch), \
                    mock.patch.object(transcript, "captions_file", fetch), tempfile.TemporaryDirectory() as d, \
                    mock.patch.object(config, "DATA", Path(d)):
                return approve.inspect("Bài hát", "3:00", "v", **kw)

        def down(_):
            raise transcript.Unavailable("429")
        with self.assertRaises(transcript.Unavailable):  # no answer is not "no captions"
            look(info | track, down)
        with self.assertRaises(transcript.Unavailable):  # half a storyboard is not a storyboard
            look(info, down, trusted={"UC1"})
        self.assertIn("no_subtitles", look(info, lambda _: b"x")["reject"])
        song = look(info, lambda _: b"x", trusted={"UC1"})  # trusted channel: the pictures decide
        self.assertEqual((song["reject"], len(song["sheets"])), (None, 1))
        self.assertEqual(look(info | {"formats": []}, lambda _: b"x", trusted={"UC1"})["reject"], "no storyboard")
        self.assertEqual(look(None, down, bad={"v"})["reject"], "judged bad before")  # no request at all

    def test_judge_needs_pictures(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, "DATA", Path(d)):
            config.save(f"runs/{config.today()}/approve_review.json",
                        {"A": {"title": "A", "dur": "3:02", "id": "a", "channel": "K", "reject": None, "sheets": []}})
            with self.assertRaises(ValueError):
                approve.judge([{"id": "a", "verdict": "pass", "reason": "calm"}])
            self.assertEqual(approve.judge([{"id": "a", "verdict": "block", "reason": "no pictures"}])["block"], 1)

    def test_screen_checks(self):
        nav = '<node content-desc="Home" selected="{}" bounds="[0,928][480,1080]"/>'
        banner = '<node text="Parent approval mode" bounds="[0,888][1920,928]"/>'
        menu = '<node content-desc="Approve content menu" bounds="[1760,744][1888,872]"/>'
        browse = "<h>" + menu + banner + nav.format("true") + "</h>"
        self.assertTrue(approve.on_browse(browse))
        self.assertFalse(approve.on_browse("<h>" + banner + nav.format("false") + "</h>"))  # search page
        self.assertFalse(approve.on_browse('<h><node content-desc="Back"/></h>'))  # a video is playing
        self.assertFalse(approve.on_browse(browse.replace("</h>", '<node resource-id="x/channel_title" text="N"/></h>')))
        self.assertEqual(approve.find(browse, "Home"), [0, 928, 480, 1080])
        self.assertEqual(approve.tappable([568, 240, 620, 292], browse), (594, 266))
        self.assertIsNone(approve.tappable([1784, 800, 1836, 852], browse))  # under the floating menu button
        self.assertIsNone(approve.tappable([568, 900, 620, 952], browse))  # under the banner

    def test_open_tab_taps_once(self):
        page = lambda on: ("<h>" + '<node text="YouTube Kids"/>' + "".join(
            f'<node text="{t}" selected="{str(t == on).lower()}" bounds="[{i},0][{i + 2},2]"/>'
            for i, t in ((100, "All"), (200, "Music"))) + "</h>")
        on, taps = ["All"], []

        class Fake(approve.Phone):
            def browse(self):
                return page(on[0])

            def tap(self, x, y, wait=2):  # a chosen tab tapped again falls back to "All", as in the app
                taps.append(x)
                on[0] = "Music" if x == 201 and on[0] != "Music" else "All"
        for _ in range(2):
            self.assertTrue(approve.selected(Fake().open_tab("Music"), "Music"))
        self.assertEqual(taps, [201])

    def test_channel_page(self):
        page = ('<h><node resource-id="x:id/channel_title" text="Numberblocks"/>'
                '<node content-desc="Approve channel" bounds="[1718,131][1888,171]"/>'
                '<node content-desc="Approve video" bounds="[568,284][620,336]"/><node text="3:26"/><node text="Nine"/></h>')
        self.assertEqual(approve.channel_title(page), "Numberblocks")
        self.assertIsNone(approve.channel_title("<h/>"))
        self.assertEqual([t["bounds"] for t in approve.parse_tiles(page)], [[568, 284, 620, 336]])  # never the channel's "+"

    def test_withdraw(self):
        tile = '<h><node content-desc="{}" bounds="[568,284][620,336]"/><node text="3:26"/><node text="Bad"/>' \
               '<node text="Parent approval mode" bounds="[0,888][1920,928]"/></h>'
        screens = [tile.format("Video Approved"), tile.format("Approve video")]
        taps = []

        class Fake:
            def tap(self, x, y):
                taps.append((x, y))
                screens.pop(0)
        state = {"withdraw": {"Bad": "dark"}, "tiles": {"Bad": [True, "approved"]}, "approved": 1, "earlier": {}}
        approve.withdraw(Fake(), lambda: screens[0], state, lambda *_: None)
        self.assertEqual((taps, state["approved"], state["withdraw"]), ([(594, 310)], 0, {}))
        self.assertEqual(state["tiles"]["Bad"], [False, "withdrawn: dark"])
        approve.withdraw(Fake(), lambda: screens[0], state, lambda *_: None)
        self.assertEqual(len(taps), 1)  # nothing left to undo: no tap, or it would approve again


class Seasons(unittest.TestCase):
    def test_lunar_dates(self):
        from ytkids import seasons
        for (d, m, y), want in (((1, 1, 2025), "2025-01-29"), ((1, 1, 2026), "2026-02-17"), ((1, 1, 2027), "2027-02-06"),
                                ((1, 1, 2028), "2028-01-26"), ((15, 8, 2025), "2025-10-06"), ((15, 8, 2026), "2026-09-25"),
                                ((15, 7, 2025), "2025-09-06"), ((10, 3, 2026), "2026-04-26")):
            self.assertEqual(seasons.lunar_to_solar(d, m, y).isoformat(), want)

    def test_windows_and_titles(self):
        import datetime as dt
        from ytkids import seasons
        dec, jul = dt.date(2026, 12, 13), dt.date(2026, 7, 1)
        self.assertEqual(seasons.active(dec), ["christmas"])
        self.assertEqual(seasons.window("tet", dec), (dt.date(2027, 1, 16), dt.date(2027, 2, 20)))
        self.assertIn("tet", seasons.active(dt.date(2027, 2, 10)))
        with mock.patch.object(config, "today", return_value="2026-12-13"):
            self.assertIsNone(approve.title_screen("Jingle Bells | Christmas Songs for Kids", "3:00"))
            self.assertEqual(approve.title_screen("Scary Christmas Zombie", "3:00"), "title")  # other words still count
            self.assertEqual(approve.title_screen("Santa Prank", "3:00"), "title")
        with mock.patch.object(config, "today", return_value="2026-07-01"):
            self.assertEqual(approve.title_screen("Jingle Bells | Christmas Songs for Kids", "3:00"), "title")
        with mock.patch.object(config, "today", return_value="2026-08-25"):
            self.assertEqual(approve.title_screen("Cúng cô hồn rằm tháng 7", "3:00"), "title")  # never, even in Vu Lan
        self.assertEqual(len(seasons.SEASONS), 15)
        for sid, y, want in (("easter", 2026, "2026-04-05"), ("easter", 2027, "2027-03-28"), ("easter", 2025, "2025-04-20"),
                             ("mothers_day", 2027, "2027-05-09"), ("fathers_day", 2027, "2027-06-20"),
                             ("mothers_day", 2026, "2026-05-10"), ("earth_day", 2027, "2027-04-22")):
            self.assertEqual(seasons.day_of(sid, y).isoformat(), want, sid)
        with mock.patch.object(config, "today", return_value="2027-03-25"):
            self.assertIsNone(approve.title_screen("Easter Egg Hunt Song | Easter Bunny", "3:00"))
        for t in ("Day of the Dead Song", "Día de Muertos", "Valentine's Day Song", "April Fools Prank", "Cá tháng Tư",
                  "Black Friday Toys", "St. Patrick's Day", "Lễ Thanh Minh", "Friday the 13th", "Squid Game Song",
                  "Xá tội vong nhân", "Walpurgis Night"):
            self.assertTrue(seasons.ALWAYS_SKIP.search(t), t)
            self.assertEqual(approve.title_screen(t, "3:00"), "title", t)
        for t in ("Bé Thanh Minh hát", "Count to 11", "Five Little Ducks", "Phục sinh"):
            self.assertFalse(seasons.ALWAYS_SKIP.search(t), t)
        with mock.patch.object(config, "profile", return_value={"seasons": {"off": ["christmas"]}}):
            self.assertEqual(seasons.active(dec), [])


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old, config.DATA = config.DATA, Path(self.tmp.name)

    def tearDown(self):
        config.DATA = self.old
        self.tmp.cleanup()

    def approve_two(self, day):
        config.save(f"runs/{day}/approve_review.json", {
            "Count to 10": {"title": "Count to 10", "dur": "3:00", "id": "c", "channel": "K", "reject": None,
                            "accepted": True, "why": "calm"},
            "Jingle Bells": {"title": "Jingle Bells", "dur": "2:00", "id": "x", "channel": "K", "reject": None,
                             "accepted": True, "why": "song", "season": "christmas"}})
        config.save(f"runs/{day}/approve_cache.json", {"approved": 2, "dur": {"Count to 10": "3:00", "Jingle Bells": "2:00"},
                                                      "tiles": {"Count to 10": [True, "approved"], "Jingle Bells": [True, "approved"]}})
        config.save("approve_index.json", {"count to 10": [[180, "c", "reviewed: K"]], "jingle bells": [[120, "x", "reviewed: K"]]})

    def test_core_and_seasonal(self):
        from ytkids import ledger
        self.approve_two("2026-12-10")
        with mock.patch.object(config, "today", return_value="2026-12-13"):
            led = ledger.rebuild()
            self.assertEqual({k: v["list"] for k, v in led["videos"].items()}, {"c": "core", "x": "seasonal"})
            self.assertEqual(set(ledger.expected()), {"c", "x"})
            self.assertEqual(approve.off_season(), {})
            self.assertEqual(set(approve.approvable()), {"count to 10", "jingle bells"})
        with mock.patch.object(config, "today", return_value="2027-01-05"):  # Christmas is over
            self.assertEqual(set(ledger.expected()), {"c"})
            self.assertEqual(approve.off_season(), {"Jingle Bells": "off season (christmas)"})
            self.assertEqual(approve._load_state("none")["withdraw"], {"Jingle Bells": "off season (christmas)"})
            self.assertEqual(set(approve.approvable()), {"count to 10"})
            config.save("runs/2027-01-05/approve_cache.json", {"approved": 0, "tiles": {"Jingle Bells": [False, "withdrawn: off season (christmas)"]}})
            led = ledger.rebuild()
            self.assertEqual(led["videos"]["x"]["want"], "approved")  # still good: next December it comes back
            self.assertEqual(approve.off_season(), {})
        with mock.patch.object(config, "today", return_value="2027-12-05"):
            self.assertIn("jingle bells", approve.approvable())

    def test_cleared_list(self):
        from ytkids import ledger
        config.save("runs/2026-12-10/approve_review.json", {})
        config.save("runs/2026-12-10/approve_cache.json", {"approved": 30, "tiles": {f"V{i}": [True, "approved"] for i in range(30)}})
        config.save("approve_index.json", {f"v{i}": [[60, f"id{i}", "reviewed: K"]] for i in range(30)})
        with mock.patch.object(config, "today", return_value="2026-12-13"):
            c = ledger.check({"confirmed": ["V1", "V2", "V3"]})
            self.assertEqual((c["expected"], c["seen"], c["cleared"]), (30, 3, True))
            c = ledger.check({"confirmed": [f"V{i}" for i in range(25)]})
            self.assertFalse(c["cleared"])
            self.assertEqual(ledger.load()["videos"]["id1"]["last_seen"], "2026-12-13")

    def test_backup(self):
        import subprocess
        from ytkids import ledger
        self.approve_two("2026-12-10")
        with tempfile.TemporaryDirectory() as dest:
            subprocess.run(["git", "init", "-q", dest], check=True)
            subprocess.run(["git", "-C", dest, "config", "user.email", "t@t"], check=True)
            subprocess.run(["git", "-C", dest, "config", "user.name", "t"], check=True)
            with mock.patch.object(config, "today", return_value="2026-12-13"):
                names = ledger.backup(dest, log=lambda *a: None)
            self.assertIn("approved.json", names)
            self.assertTrue((config.DATA / "backups/2026-12-13/approve_index.json").exists())
            self.assertTrue((Path(dest) / "history/2026-12-13/approved.json").exists())
            log = subprocess.run(["git", "-C", dest, "log", "--oneline"], capture_output=True, text=True).stdout
            self.assertIn("backup", log)
            (config.DATA / "approved.json").unlink()
            self.assertEqual(ledger.restore_files(dest), ["approved.json"])


class LeftModeTest(unittest.TestCase):
    def test_left_mode(self):
        from ytkids.approve import left_mode
        node = '<hierarchy><node text="{}" content-desc="" bounds="[0,0][10,10]"/></hierarchy>'
        self.assertTrue(left_mode(node.format("Approved for you")))
        self.assertTrue(left_mode(node.format("x"), "mCurrentFocus=Window{1 u0 com.google.android.apps.youtube.kids/.settings.parent.ProfileSettingsActivity}"))
        self.assertFalse(left_mode(node.format("Parent approval mode"), "MainActivity"))


class BackableTest(unittest.TestCase):
    def test_backable(self):
        from ytkids.approve import backable
        node = '<hierarchy><node text="{}" content-desc="{}" resource-id="{}" bounds="[0,0][10,10]"/></hierarchy>'
        self.assertTrue(backable(node.format("", "Video - double tap to navigate to channel", "")))
        self.assertTrue(backable(node.format("Clear query", "", "")))
        self.assertTrue(backable(node.format("Kids", "", "com.google.android.apps.youtube.kids:id/channel_title")))
        self.assertFalse(backable(node.format("Parent approval mode", "", "")))


class ChannelTileTest(unittest.TestCase):
    """13/12/2026: a channel tile in the browse list made browse() think it was on a channel page and press Back,
    which ends approval mode."""
    K = "com.google.android.apps.youtube.kids:id/"
    LIST = ('<hierarchy><node resource-id="{k}recycler_view" bounds="[0,0][1920,1080]">'
            '<node resource-id="{k}tile_footer" bounds="[66,807][638,910]">'
            '<node text="Some Channel" resource-id="{k}channel_title" bounds="[66,809][638,869]"/></node></node>'
            '<node text="Parent approval mode" bounds="[0,888][1920,928]"/>'
            '<node content-desc="Home" selected="true" bounds="[0,928][480,1080]"/></hierarchy>')
    PAGE = ('<hierarchy><node text="Some Channel" resource-id="{k}channel_title" bounds="[200,100][800,160]"/>'
            '<node text="Parent approval mode" bounds="[0,888][1920,928]"/></hierarchy>')

    def test_tile_is_not_a_channel_page(self):
        xml = self.LIST.format(k=self.K)
        self.assertIsNone(approve.channel_title(xml))
        self.assertTrue(approve.on_browse(xml))
        self.assertFalse(approve.backable(xml))

    def test_channel_page(self):
        self.assertEqual(approve.channel_title(self.PAGE.format(k=self.K)), "Some Channel")


class PlayerBackTest(unittest.TestCase):
    def test_player_without_controls_is_backable(self):
        # 13/12/2026: the player with its controls hidden shows no "navigate to channel" button
        xml = ('<hierarchy><node resource-id="com.google.android.apps.youtube.kids:id/watch_player" '
               'content-desc="full screen video player" bounds="[0,0][1920,1080]"/>'
               '<node text="Parent approval mode" bounds="[0,888][1920,928]"/></hierarchy>')
        self.assertTrue(approve.backable(xml))
