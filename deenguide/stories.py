"""Prophet and Islamic stories.

Every story is a small curated record (data/stories/stories.json): a short summary written for DeenGuide, plus the
verses (ranges of the full Quran) and hadith it is based on. The text of the verses and hadith is always read from the
verified data, never typed. The summary is labelled as a summary; the sources are what counts."""
import json
import re
from functools import lru_cache

from . import config, content, reader

GROUPS = ("Prophets", "Quranic narratives", "Hadith stories")
INDEX_ID = "_index"
_INTENT = re.compile(r"\b(stor(y|ies)|tell me about|who (was|is)|life of|history of|tale of)\b", re.I)
_LIST_INTENT = re.compile(r"(stories|story) (of|about) (the )?(prophets?|islam\w*)|islamic stories|prophets? stories|"
                          r"list of stories|what stories|which stories|prophet stories", re.I)
MAX_INLINE_HADITH = 1100          # longer hadith are cited in chat but read in the Stories tab


@lru_cache(maxsize=1)
def load() -> list[dict]:
    return json.loads((config.DATA_DIR / "stories" / "stories.json").read_text(encoding="utf-8"))


def get(story_id: str) -> dict | None:
    return next((s for s in load() if s["id"] == story_id), None)


def by_group(group: str | None = None) -> list[dict]:
    return [s for s in load() if not group or group == "all" or s["group"] == group]


def parse_range(text: str) -> tuple[int, int, int]:
    """'12:4-20' -> (12, 4, 20);  '9:40' -> (9, 40, 40)."""
    m = re.fullmatch(r"(\d{1,3}):(\d{1,3})(?:-(\d{1,3}))?", text.strip())
    if not m:
        raise ValueError(f"bad passage {text!r}")
    s, a = int(m.group(1)), int(m.group(2))
    b = int(m.group(3)) if m.group(3) else a
    if not (1 <= a <= b <= reader.verse_count(s)):
        raise ValueError(f"passage out of range {text!r}")
    return s, a, b


def passage_verses(passage: dict) -> list[dict]:
    s, a, b = parse_range(passage["quran"])
    return [{"ref": content.quran_ref(s, i), "surah": s, "a": i, "ar": v["ar"], "en": v["en"]}
            for i, v in enumerate(reader.get_surah(s)["verses"][a - 1:b], start=a)]


def story_refs(story: dict) -> list[str]:
    return [v["ref"] for p in story["passages"] for v in passage_verses(p)]


def key_refs(story: dict, limit: int = 4) -> list[str]:
    """The first verse of each passage: a short, citable outline of the story."""
    out = []
    for p in story["passages"][:limit]:
        s, a, _ = parse_range(p["quran"])
        out.append(content.quran_ref(s, a))
    return out


def first_ref(story: dict) -> str | None:
    refs = key_refs(story, 1)
    return refs[0] if refs else (story["hadith"][0] if story["hadith"] else None)


@lru_cache(maxsize=1)
def _ref_index() -> dict[str, list[str]]:
    idx: dict[str, list[str]] = {}
    for s in load():
        for ref in story_refs(s) + s["hadith"]:
            idx.setdefault(ref, []).append(s["id"])
    return idx


def stories_for_evidence(evidence: list[dict]) -> list[dict]:
    """Stories that the cited verses/hadith belong to (used to point chat answers to the Stories tab)."""
    seen, out = set(), []
    for e in evidence:
        for sid in _ref_index().get(e["id"], []):
            if sid not in seen:
                seen.add(sid)
                out.append(get(sid))
    return out


# ------------------------------------------------------------------ asking about stories in chat
def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9\- ]+", " ", text.lower()).split())


def match_question(text: str) -> str | None:
    """A story id when the message clearly asks for a story/person we have ('story of Yusuf'); else None."""
    if not _INTENT.search(text or ""):
        return None
    t, best, best_len = _norm(text), None, 0
    for s in load():
        for alias in [*s["aliases"], s["title"]]:          # the full title too, so suggested questions always match
            a = _norm(alias)
            if len(a) > best_len and re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", t):
                best, best_len = s["id"], len(a)
    return best


def is_list_request(text: str) -> bool:
    return bool(_LIST_INTENT.search(text or ""))


def index_markdown() -> str:
    lines = ["### 📖 Stories I can tell", ""]
    for g in GROUPS:
        lines += [f"**{g}**", ""] + [f"- {s['title']}" for s in by_group(g)] + [""]
    lines.append("Ask for any of them, for example “Tell me the story of Prophet Yusuf”, or open the Stories tab to read them in full.")
    return "\n".join(lines)


def evidence_for(story: dict) -> list[dict]:
    """Citable evidence for a chat reply: first verse of each passage, plus short hadith in full."""
    out = []
    for ref in key_refs(story):
        info = content.resolve_ref(ref)
        out.append({"id": ref, "source_type": "quran", "citation": info["title"], "text": info["en"],
                    "arabic": info["arabic"], "extra": {}})
    for hid in story["hadith"]:
        info = content.resolve_ref(hid)
        if info and len(info["en"]) <= MAX_INLINE_HADITH:
            out.append({"id": hid, "source_type": "hadith", "citation": info["title"], "text": info["en"],
                        "arabic": info["arabic"], "extra": {"grade": info["extra"]} if info["extra"] else {}})
    return out


def long_hadith_titles(story: dict) -> list[str]:
    return [content.resolve_ref(h)["title"] for h in story["hadith"]
            if len(content.resolve_ref(h)["en"]) > MAX_INLINE_HADITH]


# ------------------------------------------------------------------ for the chat's search index
def story_verses_for_rag() -> list[dict]:
    """Every verse used by a story, in the same record format as data/quran.json, so chat can retrieve and cite them."""
    seen, out = set(), []
    for s in load():
        for p in s["passages"]:
            for v in passage_verses(p):
                if v["ref"] in seen:
                    continue
                seen.add(v["ref"])
                out.append({"surah": v["surah"], "ayah": v["a"], "surah_name": reader.get_surah(v["surah"])["name"],
                            "arabic": v["ar"], "translation": v["en"],
                            "translation_source": "Saheeh International (Tanzil); story passage"})
    return out
