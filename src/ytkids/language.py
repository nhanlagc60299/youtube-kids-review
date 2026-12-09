"""Language checks: title/tags scripts and 3 sampled transcript sentences.

Contributors: to support another language, add its stopwords to STOP (and a script range to FOREIGN
if it does not use Latin letters). Unknown language = blocked, so missing stopwords only cost false blocks.
"""
import random
import re

# Scripts / words of languages other than the allowed ones. Many channels never declare their language.
# ponytail: Latin-script languages (Spanish, Indonesian…) are only caught through a few common words.
FOREIGN = [("hi", r"[ऀ-ॿ]"), ("th", r"[฀-๿]"), ("ko", r"[가-힯ᄀ-ᇿ]"),
           ("ja", r"[぀-ヿ]"), ("zh", r"[一-鿿]"), ("ar", r"[؀-ۿ]"),
           ("ru", r"[Ѐ-ӿ]"), ("ta", r"[஀-௿]"), ("bn", r"[ঀ-৿]"),
           ("es", r"(?i)\b(canci[oó]n(es)?|ni[nñ]os|para niños|en español|infantiles?)\b"),
           ("pt", r"(?i)\b(can[cç][oõ]es|m[uú]sicas? infantis|desenho animado|para crianças)\b"),
           ("id", r"(?i)\b(lagu anak|anak anak|bahasa indonesia)\b")]
NON_LATIN = FOREIGN[:9]

VI_CHARS = re.compile(r"[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)
STOP = {  # very common words; English includes numbers because kids' videos count a lot
    "en": set("the a an and is are you i to it in on of this that what can my your we let's lets it's i'm me here "
              "there with one two three four five six seven eight nine ten yes no hello goodbye song sing do say "
              "look".split()),
    "es": set("el los las que y es una un de por para con muy hola niños canción vamos".split()),
    "pt": set("o os as que e é uma um não você com para muito olá vamos crianças".split()),
    "id": set("yang dan ini itu aku kamu ada tidak dengan untuk anak ayo".split()),
}


def title_languages(text):
    """Language codes whose script or marker words appear in a title/tags string."""
    return [code for code, rx in FOREIGN if re.search(rx, text)]


def sentence_lang(s):
    """Guess one sentence's language: a code, or None when it cannot be told."""
    if VI_CHARS.search(s):
        return "vi"
    for code, rx in NON_LATIN:
        if re.search(rx, s):
            return code
    words = set(re.findall(r"[a-zà-ÿ']+", s.lower()))
    hits = {c: len(words & w) for c, w in STOP.items()}
    best = max(hits, key=hits.get)
    need = 1 if best == "en" else 2  # "la la la" is not enough to call it Spanish
    return best if hits[best] >= need and list(hits.values()).count(hits[best]) == 1 else None


def sentences(cues, min_words=6):
    """Join short caption cues into sentences of >= min_words words; drop [Music], >>, ♪."""
    out, cur = [], []
    for c in cues or []:
        cur += re.sub(r"\[[^\]]*\]|>>|[♪♫]", " ", c).split()
        if len(cur) >= min_words:
            out.append(" ".join(cur))
            cur = []
    if cur and (len(cur) >= 3 or not out):
        out.append(" ".join(cur))
    return out


def lang_check(cues, video_id, allowed=("vi", "en")):
    """Sample 3 sentences – first, one random middle, last – and tag each with its language.

    -> (["[vi] sentence", ...], flags). A sentence in another language -> lang_xx. No sentence in an
    allowed language -> lang_unknown (blocked). YouTube's own language guess is NOT used: tested
    2026-12-09, Vietnamese songs were guessed "en" and a Ms Rachel song "nl"."""
    ss = sentences(cues)
    if not ss:
        return [], ["lang_unknown:no_speech"]
    picks = [0, random.Random(video_id).randint(1, len(ss) - 2) if len(ss) > 2 else 0, len(ss) - 1]
    sample = [(ss[k], sentence_lang(ss[k])) for k in dict.fromkeys(picks)]
    langs = {lang for _, lang in sample}
    out = [f"lang_{lang}" for lang in sorted(langs - {None, *allowed})]
    if not langs & set(allowed) and not out:
        out.append("lang_unknown")
    return [f"[{lang or '?'}] {s}" for s, lang in sample], out
