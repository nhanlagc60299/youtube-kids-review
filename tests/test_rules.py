import json
import tempfile
import unittest
from pathlib import Path

from ytkids import config, policy, review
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
                        ("PAW Patrol: The Movie | Official Trailer", ["trailer"]), ("Super Why! Full Episode", []),
                        ("Truck Trailer Song for Kids", []), ("Super Simple Songs", []), ("Vlog đi chơi cùng bố #vlog", ["vlog"]),
                        ("AnAn ToysReview TV", ["vlog"]), ("Chào buổi sáng nào! | Một ngày của Cá Mập con", []), ("Bedtime Routine Song", [])):
            self.assertEqual(categories(t), want, t)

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

    def test_policy_search(self):
        for lang in ("en", "vi"):
            r = policy.search("lang_unknown", lang=lang)
            self.assertTrue(r["matches"] and "lang_unknown" in r["matches"][0]["text"], lang)


if __name__ == "__main__":
    unittest.main()
