ORDER = {"quran": 0, "hadith": 1, "reference_doc": 2, "story": 3}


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


def render_answer(explanation: str, evs: list[dict], notes: list[str], extras: list[str] | None = None) -> str:
    parts = [explanation.strip()]
    if evs:
        parts += ["### Evidence", render_evidence(evs),
                  "### Sources", "\n".join(f"- {e['citation']}" for e in evs)]
    parts += [x for x in (extras or []) if x]
    parts += [f"⚠️ {n}" for n in notes if n]
    return "\n\n".join(parts)


METHOD_LABELS = {"keyword": "🔎 keyword", "vector": "🧠 meaning", "previous answer": "💬 earlier in this chat"}


def render_transparency(conf: dict, search_info: dict, evs: list[dict]) -> str:
    """Shows the work: confidence and why, the searches run, and how each source was found."""
    lines = ["### How this answer was found",
             f"**Confidence: {conf['level']} ({conf['score']}/100)**, a rule-based estimate, not a guarantee."]
    lines += [f"- {r}" for r in conf["reasons"]]
    queries = (search_info or {}).get("queries") or []
    if queries:
        lines += ["", "**Searches run:** " + " · ".join(f"“{q}”" for q in queries)]
    if (search_info or {}).get("candidates") is not None:
        lines.append(f"**Candidates examined:** {search_info['candidates']}"
                     + (" (after widening the search)" if search_info.get("retried") else ""))
    rows = []
    for e in evs:
        t = e.get("trace") or {}
        if not t.get("methods"):
            continue
        how = " + ".join(METHOD_LABELS.get(m, m) for m in t["methods"])
        detail = f" · rank #{t['rank']}" if t.get("rank") else ""
        if t.get("queries"):
            detail += f" · matched {t['found_by']}/{t['queries']} searches"
        rows.append(f"- {e['citation']}: {how}{detail}")
    if rows:
        lines += ["", "**Sources:**"] + rows
    return "\n".join(lines)
