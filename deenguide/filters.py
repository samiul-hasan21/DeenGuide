"""Source filters chosen in the UI (which collections / hadith books may be searched)."""
SOURCES = ("quran", "hadith", "reference_docs")
SOURCE_LABELS = {"quran": "Quran", "hadith": "Hadith", "reference_docs": "Reference documents"}
HADITH_COLLECTIONS = ("Sahih al-Bukhari", "Sahih Muslim")


def _pick(allowed, value):
    """None -> everything. A list (even empty) -> only those, in canonical order."""
    return list(allowed) if value is None else [a for a in allowed if a in value]


def normalize_filters(raw: dict | None = None) -> dict:
    raw = raw or {}
    sources = _pick(SOURCES, raw.get("sources"))
    books = _pick(HADITH_COLLECTIONS, raw.get("hadith_collections"))
    if not books and "hadith" in sources:       # hadith enabled but no book selected
        sources.remove("hadith")
    return {"sources": sources, "hadith_collections": books}


def is_restricted(f: dict) -> bool:
    return f["sources"] != list(SOURCES) or f["hadith_collections"] != list(HADITH_COLLECTIONS)


def describe(f: dict) -> str:
    if not f["sources"]:
        return "no sources"
    parts = []
    for s in f["sources"]:
        label = SOURCE_LABELS[s]
        if s == "hadith" and len(f["hadith_collections"]) < len(HADITH_COLLECTIONS):
            label += " (" + ", ".join(f["hadith_collections"]) + ")"
        parts.append(label)
    return " + ".join(parts)
