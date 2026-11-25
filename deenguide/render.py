ORDER = {"quran": 0, "hadith": 1, "reference_doc": 2}


def sort_evidence(evs: list[dict]) -> list[dict]:
    return sorted(evs, key=lambda e: ORDER[e["source_type"]])


def render_evidence(evs: list[dict]) -> str:
    blocks = []
    for e in evs:
        lines = [f"**{e['citation']}**"]
        if e["arabic"]:
            lines.append(f"> {e['arabic']}")
        lines.append(f"> {e['text']}")
        extra = e.get("extra", {})
        if extra.get("grade"):
            lines.append(f"*Grade: {extra['grade']}*")
        if extra.get("translation_source"):
            lines.append(f"*Translation: {extra['translation_source']}*")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def render_answer(explanation: str, evs: list[dict], notes: list[str]) -> str:
    parts = [explanation.strip()]
    if evs:
        parts += ["### Evidence", render_evidence(evs),
                  "### Sources", "\n".join(f"- {e['citation']}" for e in evs)]
    parts += [f"⚠️ {n}" for n in notes if n]
    return "\n\n".join(parts)
