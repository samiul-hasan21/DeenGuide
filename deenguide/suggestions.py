"""Contextual follow-up questions: suggested from what was just shown (the verses, hadith and related stories),
the kind of question, and what the person has ALREADY asked, so nothing is repeated. No model call needed."""
import re

from . import stories

STARTERS = ["What does the Quran say about patience?", "Tell me the story of Prophet Yusuf",
            "I feel anxious about my future"]
MORE_STARTERS = ["Give me a hadith about kindness", "What does the Quran say about forgiveness?",
                 "Tell me the story of Prophet Musa", "How can I find peace of mind?"]


def _short(citation: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*$", "", citation).strip()


def _norm(q: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", (q or "").lower()).split())


def _finish(cands, asked, limit):
    seen = {_norm(a) for a in asked}
    out = []
    for c in cands:
        if _norm(c) not in seen and c not in out:
            out.append(c)
    return out[:limit]


def starters(asked=(), limit: int = 3) -> list[str]:
    return _finish(STARTERS + MORE_STARTERS, asked, limit)


def suggest(category: str, evidence: list[dict], related_stories: list[dict], asked=(), limit: int = 3) -> list[str]:
    quran = [e for e in evidence if e.get("source_type") == "quran"]
    hadith = [e for e in evidence if e.get("source_type") == "hadith"]
    cands = []
    if quran:
        cands.append(f"What does {_short(quran[0]['citation'])} mean in simple words?")
    elif hadith:
        cands.append(f"Explain {_short(hadith[0]['citation'])} in simple words")
    if quran and not hadith:
        cands.append("Is there a hadith about this?")
    elif hadith and not quran:
        cands.append("Is there a verse in the Quran about this?")
    if related_stories:
        cands.append(f"Tell me the story of {related_stories[0]['title']}")
    if category == "emotional_support":
        cands.append("How can I apply this in my daily life?")
    elif category == "religious_ruling":
        cands.append("Which verses and hadith relate to this topic?")
    cands += ["Show me another verse on this topic", "Show me another hadith on this topic"]
    out = _finish(cands, asked, limit)
    return out if len(out) >= 2 else _finish(out + STARTERS + MORE_STARTERS, asked, limit)


def for_story(story: dict, asked=(), limit: int = 3) -> list[str]:
    cands = []
    refs = stories.key_refs(story, 1)
    if refs:
        from . import content
        cands.append(f"What does {_short(content.resolve_ref(refs[0])['title'])} mean in simple words?")
    group = stories.by_group(story["group"])
    if len(group) > 1:
        nxt = group[(group.index(story) + 1) % len(group)]
        cands.append(f"Tell me the story of {nxt['title']}")
    cands.append("What can I learn from this story?")
    return _finish(cands + STARTERS, asked, limit)
