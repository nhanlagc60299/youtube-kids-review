"""Search the review policy (docs/<lang>/criteria.md) by section, so Claude reads only what it needs."""
import re
import unicodedata

from . import config


def _fold(s):
    """Lowercase, no Vietnamese tone marks: "Rùng rợn" and "rung ron" match."""
    s = unicodedata.normalize("NFD", s.casefold().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def sections(lang=None):
    lang = lang or config.profile().get("reply_language", "en")
    f = config.asset("docs") / lang / "criteria.md"
    if not f.exists():
        f = config.asset("docs") / "en" / "criteria.md"
    out = []
    for part in re.split(r"(?m)^(?=#{1,3} )", f.read_text()):
        if part.strip():
            out.append((part.splitlines()[0].lstrip("# ").strip(), part.strip()))
    return out


def search(query, limit=3, lang=None):
    """Best-matching sections (title words weigh 3x) + every section title, so a follow-up can name one."""
    words = set(re.findall(r"\w+", _fold(query)))
    secs = sections(lang)
    scored = []
    for title, body in secs:
        score = 3 * len(words & set(re.findall(r"\w+", _fold(title)))) + len(words & set(re.findall(r"\w+", _fold(body))))
        if score:
            scored.append((score, title, body))
    scored.sort(key=lambda x: -x[0])
    return {"matches": [{"section": t, "text": b} for _, t, b in scored[:limit]],
            "all_sections": [t for t, _ in secs]}
