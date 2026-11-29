"""Shared, read-only access to the verified content used by Today, Quiz, Bookmarks and Journal.

A "ref" is a canonical string:  quran:<surah>:<ayah>   (any of the 6,236 verses)
                                hadith:<collection-slug>:<number>   (the curated hadith, same ids as the chat uses)"""
import json
import re
from functools import lru_cache

from . import config, reader
from .ingest import _slug


@lru_cache(maxsize=1)
def curated_quran() -> list[dict]:
    return json.loads((config.DATA_DIR / "quran.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def curated_hadith() -> list[dict]:
    rows = json.loads((config.DATA_DIR / "hadith.json").read_text(encoding="utf-8"))
    for r in rows:
        r["id"] = f"hadith:{_slug(r['collection'])}:{r['number']}"
    return rows


@lru_cache(maxsize=1)
def hadith_by_id() -> dict[str, dict]:
    return {h["id"]: h for h in curated_hadith()}


def quran_ref(surah: int, ayah: int) -> str:
    return f"quran:{int(surah)}:{int(ayah)}"


_QURAN_RE = re.compile(r"(?:quran[\s:]*)?(\d{1,3})\s*[:.\-]\s*(\d{1,3})")


def parse_ref(text) -> str | None:
    """Accepts '2:153', 'Quran 2:153', 'quran:2:153' or a hadith id. Returns the canonical ref or None."""
    t = (text or "").strip().lower() if isinstance(text, str) else ""
    if not t:
        return None
    if t.startswith("hadith:"):
        for hid in hadith_by_id():
            if hid.lower() == t:
                return hid
        return None
    m = _QURAN_RE.fullmatch(t)
    if not m:
        return None
    s, a = int(m.group(1)), int(m.group(2))
    try:
        if 1 <= a <= reader.verse_count(s):
            return quran_ref(s, a)
    except ValueError:
        pass
    return None


def resolve_ref(ref) -> dict | None:
    """Everything needed to display a reference, or None if it does not exist."""
    ref = parse_ref(ref)
    if not ref:
        return None
    if ref.startswith("quran:"):
        _, s, a = ref.split(":")
        s, a = int(s), int(a)
        surah = reader.get_surah(s)
        v = surah["verses"][a - 1]
        return {"type": "quran", "ref": ref, "title": f"Quran {s}:{a} (Surah {surah['name']})",
                "arabic": v["ar"], "en": v["en"], "surah": s, "ayah": a,
                "audio": reader.audio_url(reader.DEFAULT_RECITER, s, a), "url": "", "extra": ""}
    h = hadith_by_id()[ref]
    return {"type": "hadith", "ref": ref, "title": f"{h['collection']} {h['number']}",
            "arabic": h.get("arabic", ""), "en": h["text"], "audio": "", "url": h.get("source_url", ""),
            "extra": h.get("grade", "")}
