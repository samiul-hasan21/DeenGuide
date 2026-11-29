"""Islamic knowledge quiz.

Questions about verses, surahs and hadith are GENERATED from the verified dataset, so they cannot contain an
invented fact. A few basics (pillars, well-known terms) come from small curated files in data/quiz/.
Every question has exactly 4 distinct choices, one correct, and an explanation."""
import json
import random
import re
from functools import lru_cache

from . import config, content, reader

CATEGORIES = {
    "mixed": "Mixed",
    "quran": "Quran: surahs and verses",
    "hadith": "Hadith: narrators and books",
    "basics": "Islamic basics and terms",
}
LENGTHS = (5, 10, 15)
OTHER_BOOKS = ["Sunan Abi Dawud", "Jami` at-Tirmidhi", "Sunan an-Nasa'i", "Sunan Ibn Majah", "Muwatta Malik"]
_NARRATED = re.compile(r"^Narrated\s+([^:]{2,60}):\s*(.*)$", re.S)
_DIRECT = re.compile(r"^(The Prophet|Allah.s (Messenger|Apostle)|I (heard|saw)\b)")
_PREFIX = re.compile(r"^Narrated\s+[^:]{2,60}:\s*")


@lru_cache(maxsize=1)
def _basics() -> list[dict]:
    return json.loads((config.DATA_DIR / "quiz" / "basics.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _vocab() -> list[dict]:
    return json.loads((config.DATA_DIR / "quiz" / "vocabulary.json").read_text(encoding="utf-8"))


def _short(text: str, limit: int = 320) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _mk(rng, category, kind, prompt, correct, wrong, explanation, body="", arabic=""):
    wrong = [w for w in dict.fromkeys(wrong) if w != correct]
    if len(wrong) < 3 or not correct:
        return None
    choices = rng.sample(wrong, 3) + [correct]
    rng.shuffle(choices)
    return {"kind": kind, "category": category, "prompt": prompt, "body": body, "arabic": arabic,
            "choices": choices, "answer": choices.index(correct), "explanation": explanation}


# ------------------------------------------------------------------ Quran (from the verified data)
def _q_surah_of_verse(rng):
    v = rng.choice(content.curated_quran())
    surahs = reader.load()["surahs"]
    s = surahs[v["surah"] - 1]
    wrong = rng.sample([x["name"] for x in surahs if x["name"] != s["name"]], 8)
    return _mk(rng, "quran", "surah_of_verse", "Which surah is this verse from?", s["name"], wrong,
               f"This is Quran {v['surah']}:{v['ayah']}, from Surah {s['name']} ({s['meaning']}).",
               body=_short(v["translation"]), arabic=v["arabic"])


def _q_surah_meaning(rng):
    surahs = reader.load()["surahs"]
    s = rng.choice(surahs)
    wrong = rng.sample([x["meaning"] for x in surahs if x["meaning"].lower() != s["meaning"].lower()], 8)
    return _mk(rng, "quran", "surah_meaning", f"What does the name of Surah {s['name']} mean?", s["meaning"], wrong,
               f"Surah {s['name']} is Surah {s['n']}, and its name means “{s['meaning']}”.")


def _q_verse_count(rng):
    surahs = reader.load()["surahs"]
    s = rng.choice(surahs)
    n = len(s["verses"])
    cands = [x for x in range(max(1, n - 4), n + 6) if x != n]
    return _mk(rng, "quran", "verse_count", f"How many verses does Surah {s['name']} have?", str(n),
               [str(c) for c in cands], f"Surah {s['name']} has {n} verses.")


def _q_surah_number(rng):
    surahs = reader.load()["surahs"]
    s = rng.choice(surahs)
    if rng.random() < 0.5:
        wrong = rng.sample([x["name"] for x in surahs if x["n"] != s["n"]], 8)
        return _mk(rng, "quran", "surah_number", f"Which surah is number {s['n']} in the Quran?", s["name"], wrong,
                   f"Surah {s['n']} is {s['name']} ({s['meaning']}).")
    cands = [x for x in range(max(1, s["n"] - 6), min(114, s["n"] + 6) + 1) if x != s["n"]]
    return _mk(rng, "quran", "surah_number", f"What is the number of Surah {s['name']} in the Quran?", str(s["n"]),
               [str(c) for c in cands], f"Surah {s['name']} is number {s['n']}.")


# ------------------------------------------------------------------ Hadith (from the verified data)
def _clean_name(name: str) -> str:
    return " ".join(name.replace("`", "").replace("’", "'").split())


@lru_cache(maxsize=1)
def _narrations() -> list[dict]:
    out = []
    for h in content.curated_hadith():
        if h["collection"] != "Sahih al-Bukhari":
            continue
        m = _NARRATED.match(h["text"])
        if m and _DIRECT.match(m.group(2).strip()):
            out.append({"h": h, "narrator": _clean_name(m.group(1)), "body": m.group(2).strip()})
    return out


def _q_narrator(rng):
    pool = _narrations()
    if len({p["narrator"] for p in pool}) < 4:
        return None
    p = rng.choice(pool)
    wrong = [x["narrator"] for x in pool if x["narrator"] != p["narrator"]]
    return _mk(rng, "hadith", "narrator", "Who narrated this hadith (as reported in Sahih al-Bukhari)?", p["narrator"],
               wrong, f"Sahih al-Bukhari {p['h']['number']}: narrated by {p['narrator']}.",
               body=_short(p["body"]), arabic="")


def _q_source(rng):
    h = rng.choice(content.curated_hadith())
    other_main = "Sahih Muslim" if h["collection"] == "Sahih al-Bukhari" else "Sahih al-Bukhari"
    wrong = [other_main] + rng.sample(OTHER_BOOKS, 3)
    body = _short(_PREFIX.sub("", h["text"]))
    return _mk(rng, "hadith", "source", "Which collection contains this hadith?", h["collection"], wrong,
               f"This is {h['collection']}, hadith {h['number']}.", body=body)


def _q_book(rng):
    items = [h for h in content.curated_hadith()
             if h["collection"] == "Sahih al-Bukhari" and h.get("book") and not h["book"].startswith("(")]
    if len({h["book"] for h in items}) < 4:
        return None
    h = rng.choice(items)
    wrong = [x["book"] for x in items if x["book"] != h["book"]]
    return _mk(rng, "hadith", "book", "In which book of Sahih al-Bukhari does this hadith appear?", h["book"], wrong,
               f"Sahih al-Bukhari {h['number']} appears in the book “{h['book']}”.",
               body=_short(_PREFIX.sub("", h["text"])))


# ------------------------------------------------------------------ Basics (small curated files)
def _q_basic(rng):
    b = rng.choice(_basics())
    return _mk(rng, "basics", "basic", b["q"], b["correct"], b["wrong"], b["explain"])


def _q_vocab(rng):
    vocab = _vocab()
    v = rng.choice(vocab)
    others = [x for x in vocab if x["term"] != v["term"]]
    if rng.random() < 0.5:
        return _mk(rng, "basics", "vocab", f"What does “{v['term']}” mean?", v["meaning"],
                   [x["meaning"] for x in rng.sample(others, 8)],
                   f"{v['term']}: {v['meaning']}.")
    return _mk(rng, "basics", "vocab", f"Which term means “{v['meaning']}”?", v["term"],
               [x["term"] for x in rng.sample(others, 8)], f"{v['term']}: {v['meaning']}.")


_GENERATORS = {
    "quran": [(_q_surah_of_verse, 4), (_q_surah_meaning, 2), (_q_verse_count, 2), (_q_surah_number, 2)],
    "hadith": [(_q_narrator, 3), (_q_source, 3), (_q_book, 1)],
    "basics": [(_q_basic, 4), (_q_vocab, 3)],
}


def build_quiz(category: str = "mixed", n: int = 10, seed=None) -> list[dict]:
    """n unique questions. 'mixed' rotates through the three groups so every quiz has variety."""
    rng = random.Random(seed)
    cats = list(_GENERATORS) if category == "mixed" else [category if category in _GENERATORS else "mixed"]
    if cats == ["mixed"]:
        cats = list(_GENERATORS)
    if category == "mixed":
        rng.shuffle(cats)
    out, seen, tries = [], set(), 0
    while len(out) < n and tries < n * 40:
        tries += 1
        cat = cats[len(out) % len(cats)]
        fns, weights = zip(*_GENERATORS[cat])
        q = rng.choices(fns, weights)[0](rng)
        if not q:
            continue
        key = (q["prompt"], q["body"], q["choices"][q["answer"]])
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


def validate_question(q: dict) -> list[str]:
    """Structural problems of a question (empty list = fine). Used by the tests on hundreds of generated quizzes."""
    errs = []
    ch = q.get("choices", [])
    if len(ch) != 4 or len(set(ch)) != 4:
        errs.append("needs 4 distinct choices")
    if not isinstance(q.get("answer"), int) or not 0 <= q["answer"] < len(ch):
        errs.append("bad answer index")
    if not q.get("prompt", "").strip() or not q.get("explanation", "").strip():
        errs.append("missing prompt or explanation")
    if any(not str(c).strip() for c in ch):
        errs.append("empty choice")
    return errs


def check(q: dict, choice) -> tuple[bool, str]:
    """choice = index of the picked option."""
    ok = choice == q["answer"]
    head = "✅ **Correct!**" if ok else f"❌ **Not quite.** The answer is **{q['choices'][q['answer']]}**."
    return ok, f"{head}\n\n{q['explanation']}"


def result_message(score: int, total: int) -> str:
    pct = round(100 * score / total) if total else 0
    if pct >= 90:
        return f"MashaAllah, excellent! {score}/{total} ({pct}%)"
    if pct >= 70:
        return f"Very good! {score}/{total} ({pct}%). Keep going."
    if pct >= 50:
        return f"Good effort. {score}/{total} ({pct}%). Review the answers below and try again."
    return f"{score}/{total} ({pct}%). Every learner starts somewhere; review the answers below and try again."
