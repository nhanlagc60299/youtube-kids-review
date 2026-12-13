"""Title rules: content categories, per-video flags and channel risk ratios.

The flags are hints. The final DAT/CHAN (pass/block) call is made by Claude following docs/*/criteria.md.
Contributors: add keywords to CATEGORIES, then run the tests and `ytkids scan` on a few good channels
to check you did not create false positives (see docs/en/criteria.md, "Deliberately NOT matched").
"""
import re

from .language import title_languages

# Broad filter used for transcripts, chapter titles and `scan` (Halloween + scary).
BAD_TITLE = re.compile(
    r"halloween|zombie|ghost|skeleton|\bwitch|monster|spooky|scary|trick.or.treat|pumpkin|vampire|"
    r"quái vật|ma quái|phù thủy|phù thuỷ|bộ xương|bí ngô|đáng sợ|lễ hội ma|ma cà rồng",
    re.I)

# Level – severe: blocks the video and counts toward the channel's severe ratio; moderate: blocks the
# video only; review: flag for Claude to read (easy to misfire, e.g. "Bé không nói dối" = "Don't lie");
# style: blocks the video and counts toward the channel's style ratio.
CATEGORIES = {
    "scary": ("severe", r"zombie|ghost|skeleton|(?<!cookie )monster(?! truck)|spooky|scary|vampire|"
                        r"quái vật|ma quái|bộ xương|đáng sợ|lễ hội ma|ma cà rồng"),
    "violence": ("severe", r"đánh nhau|bắn súng|\bsúng\b|thanh kiếm|chiến đấu|trừng phạt|hình phạt|đánh đòn|"
                           r"\bfight(s|ing)?\b(?! or flight)|\bpunch|\bguns?\b|\bswords?\b|\bkill|\bweapons?\b"),
    "dangerous": ("severe", r"chơi khăm|\btrolls?\b|nghịch lửa|\bpranks?\b|\bdare\b|slime ăn được|edible slime"),
    "adult": ("severe", r"\bcrush\b|hẹn hò|bạn gái|bạn trai|nụ hôn|\bgirlfriend|\bboyfriend|\bdating\b|"
                        r"tình yêu học trò"),
    "halloween": ("moderate", r"halloween|trick.or.treat|pumpkin|bí ngô|\bwitch|phù thủy|phù thuỷ"),
    "distress": ("moderate", r"\bkhóc\b|bị ốm|\btiêm\b|lạc mẹ|mẹ biến mất|bị bỏ rơi|\bcry(ing)?\b|boo ?boo|"
                             r"lost mommy|\bsick\b|vaccine"),
    "consumerism": ("moderate", r"đập hộp|trứng bất ngờ|kẹo khổng lồ|toy unboxing|surprise eggs?|giant candy|"
                                r"mukbang|toy review"),
    # Parent's choice 09/12/2026: no superheroes at all (not only Elsagate spoofs) and no movie trailers.
    "superhero": ("moderate", r"spider-?man|người nhện|superman|batman|siêu nhân|siêu anh hùng|super ?heroe?s?|"
                              r"\bhulk\b|iron ?man|captain america|avengers|\bmarvel\b|power rangers|ultraman|"
                              r"pj masks|wonder woman|\bthor\b"),
    "trailer": ("moderate", r"(?<!truck )(?<!semi )\btrailers?\b|\bteasers?\b|sneak peek|official clip|"
                            r"movie clip|phim chiếu rạp|\bra rạp\b|in theaters"),
    # Parent's choice 11/12/2026: no cartoons (phim hoạt hình) – animated story/entertainment series and films.
    # Animated LEARNING videos (letters, numbers, phonics: Numberblocks, Alphablocks…) are kept, see LEARNING.
    "cartoon": ("moderate", r"hoạt hình|\bcartoons?\b|\banime\b|animated (series|movie|film|short|story)|"
                            r"full (episodes?|movie)|"
                            r"tom (and|&|và) jerry|peppa pig|heo peppa|paw patrol|đội chó cứu hộ|\bbluey\b|"
                            r"masha (and|&|và)|doraemon|pok[eé]mon|conan|shin cậu bé|oggy|larva|robocar|"
                            r"\btayo\b|thomas (and|&) friends|dora the explorer|mickey|minnie|frozen|disney|pixar|"
                            r"\bmovie\b|\bphim\b(?! tài liệu)"),
    "bad_behavior": ("review", r"bé hư|ăn vạ|nói dối|ăn trộm|\bnaughty|bad baby|\bspoiled|\blying\b|\bstealing\b"),
    # Parent's choice 10/12/2026: vlog channels (family vlogs, kid influencers, toy reviews) are blocked whole.
    "vlog": ("style", r"(?<![a-z])vlogs?\b|review đồ chơi|toys? ?review|thử thách 24 ?(h|giờ)|"
                      r"24 ?h(ours)? challenge"),
    "brain_rot": ("style", r"skibidi|\bsigma\b|\brizz\b|gyatt|#viral|#trending|#fyp"),
    "toilet_humor": ("style", r"\bpoop|\bpee\b|\bfart|xì hơi|đi ị|\btoilet\b|\bbutt\b"),
}
CATEGORIES = {k: (lvl, re.compile(rx, re.I)) for k, (lvl, rx) in CATEGORIES.items()}
LEVEL = {k: lvl for k, (lvl, _) in CATEGORIES.items()} | {"elsagate": "severe"}
ELSAGATE = re.compile(r"spider-?man|người nhện|\belsa\b|\bhulk\b|\bjoker\b|superman|batman|siêu nhân|"
                      r"super ?heroe?s?|thor\b|iron ?man", re.I)
# Lessons ("không sợ tiêm" = not afraid of shots, "vì sao…" = why…, potty songs) are not distress/behavior/toilet.
LESSON = re.compile(r"không sợ|không nên|xấu lắm|vì sao|tại sao|\bhọc\b|kỹ năng|dạy bé|\bwhy\b|learns?\b|"
                    r"don'?t cry|potty|đi bô|toilet (song|train)|vệ sinh cá nhân|rửa tay|wash.*hands|germs", re.I)
# Animated learning videos are not "cartoon": the parent keeps them (decision 11/12/2026).
LEARNING = re.compile(r"numberblocks|alphablocks|colourblocks|phonics|\babc\b|alphabet|chữ cái|bảng chữ|"
                      r"\bđếm\b|\bcount(ing)?\b|\bnumbers?\b|\bhọc\b|dạy bé|\blearn", re.I)
CHAPTER = re.compile(r"^\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—|:]?\s*(.+?)\s*$", re.M)


def categories(title):
    """Bad-content categories of one title. ALL CAPS and many emoji are NOT brain rot: good Vietnamese
    channels write in caps and Numberblocks/CBeebies use lots of emoji (tested 2026-12-09)."""
    out = [k for k, (_, rx) in CATEGORIES.items() if rx.search(title)]
    if LESSON.search(title):
        out = [c for c in out if c not in ("distress", "bad_behavior", "toilet_humor")]
    if LEARNING.search(title):
        out = [c for c in out if c != "cartoon"]
    if len({m.lower().replace(" ", "").replace("-", "") for m in ELSAGATE.findall(title)}) >= 2:
        out.append("elsagate")  # two or more superhero/princess characters in one title
    return out


def is_bad(title):
    return bool(BAD_TITLE.search(title) or categories(title))


def risk_stats(titles, total):
    """Channel ratios over ALL its videos: severe = any severe category, style = brain rot/toilet humor."""
    cats = [categories(t) for t in titles]
    pct = lambda n: round(100 * n / max(total, 1), 1)
    severe = sum(any(LEVEL[c] == "severe" for c in cs) for cs in cats)
    style = sum(any(LEVEL[c] == "style" for c in cs) for cs in cats)
    by = {}
    for cs in cats:
        for c in cs:
            by[c] = by.get(c, 0) + 1
    return {"severe_count": severe, "severe_pct": pct(severe), "style_count": style, "style_pct": pct(style),
            "by_category": by}


def chapters(desc):
    """Chapter list in a description ("0:00 Intro", "12:30 – Lesson 3") -> [(time, name)]."""
    return CHAPTER.findall(desc or "")


def flags(v, allowed=("vi", "en")):
    """Automatic flags for a YouTube video resource (see criteria, "Automatic flags")."""
    from .youtube import seconds
    sn, sec = v["snippet"], seconds(v["contentDetails"].get("duration", "P0D"))
    ch = chapters(sn.get("description"))
    out = [f"bad_chapter:{t} {n}" for t, n in ch if is_bad(n)]
    out += [f"cat_{c}" for c in categories(sn.get("title") or "")]
    if sn.get("liveBroadcastContent") in ("live", "upcoming") or v["contentDetails"].get("duration", "P0D") in ("P0D", "PT0S"):
        out.append("livestream")
    if sec > 20 * 60 and not ch:
        out.append("long_no_chapters")
    if sec > 20 * 60:
        out.append("over_20_min")
    if not v["status"].get("madeForKids"):
        out.append("not_made_for_kids")
    for f in ("defaultAudioLanguage", "defaultLanguage"):
        lang = (sn.get(f) or "").split("-")[0].lower()
        if lang and lang not in allowed and lang != "zxx":  # zxx = no speech
            out.append(f"lang_{lang}")
    text = " ".join([sn.get("title") or ""] + (sn.get("tags") or []))
    out += [f"lang_{c}" for c in title_languages(text) if c not in allowed and f"lang_{c}" not in out]
    return out
