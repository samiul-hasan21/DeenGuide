"""Deterministic guardrails (Requirement 5). LLM-based safety check lives in graph.validate."""
import re

RULING_PATTERNS = [r"\bfatwa\b", r"\bhalal\b", r"\bharam\b", r"\bpermissible\b",
                   r"\bis it (allowed|a sin)\b", r"\bruling\b", r"\bjaiz\b"]
CRISIS_PATTERNS = [r"\bsuicid", r"\bkill myself\b", r"\bend my life\b", r"\bwant to die\b",
                   r"\bself[- ]harm\b"]

SCHOLAR_NOTE = ("This is not a fatwa or religious ruling. For a ruling on your specific "
                "situation, please consult a qualified scholar.")
CRISIS_REPLY = ("I'm really sorry you're in this much pain. You deserve immediate, real-person "
                "support: please contact your local emergency number or a crisis line right "
                "now, or reach out to someone you trust and ask them to stay with you. "
                "If you'd like, I can also share verses and hadith about hope and mercy "
                "once you're safe, but your safety comes first.")
NO_EVIDENCE_REPLY = ("I couldn't find reliable supporting evidence for this in my verified "
                     "collection, so I won't guess or invent a reference. You could rephrase "
                     "the question, or ask a qualified scholar.")


def rule_flags(text: str) -> dict:
    t = text.lower()
    return {
        "ruling": any(re.search(p, t) for p in RULING_PATTERNS),
        "crisis": any(re.search(p, t) for p in CRISIS_PATTERNS),
    }


def find_unsupported_refs(text: str, evidence: list[dict]) -> list[str]:
    """Any Quran-style 'n:n' reference in LLM text must exist in the evidence."""
    allowed = {e["id"].split(":", 1)[1] for e in evidence if e["source_type"] == "quran"}
    return [r for r in re.findall(r"\b\d{1,3}:\d{1,3}\b", text) if r not in allowed]


def hydrate_citations(used_ids: list[str], evidence: list[dict]) -> list[dict]:
    """Citations always come from retrieved metadata, never from LLM-typed text."""
    by_id = {e["id"]: e for e in evidence}
    seen, out = set(), []
    for i in used_ids:
        if i in by_id and i not in seen:
            seen.add(i)
            out.append(by_id[i])
    return out


# ---------------------------------------------------------------- small talk (no retrieval, no LLM)
ABOUT_REPLY = ("I'm DeenGuide, a study assistant for the Quran and Sunnah. I can find verses and hadith "
               "from my verified collection on a topic, help when you describe how you're feeling, and "
               "explain them with the sources shown. Try: “What does the Quran say about patience?” "
               "I don't give fatwas, so for rulings please ask a qualified scholar.")

SMALLTALK_REPLIES = {
    "salam": "Wa alaikum assalam wa rahmatullah! 😊 How can I help you today? You can ask about a "
             "topic in the Quran or Sunnah, or tell me how you're feeling.",
    "greeting": "Hello! 😊 I'm DeenGuide. Ask me about a topic in the Quran or Sunnah, or tell me what's "
                "on your mind, and I'll look for relevant verses and hadith.",
    "howareyou": "Alhamdulillah, I'm doing well, thank you for asking! 😊 How are you? "
                 "What would you like to explore today?",
    "thanks": "Wa iyyak, you're most welcome! 😊 Feel free to ask another question anytime.",
    "bye": "Allah hafiz! Take care, and come back anytime. 🌿",
    "ack": "Sure! Whenever you're ready, ask me about a topic or tell me what's on your mind.",
    "about": ABOUT_REPLY,
}

_SMALLTALK = [
    ("salam", r"(assalamu?\s?(alaikum|alaykum|alaikom)|assalamualaikum|assalamu\s?alaikum\s?wa\s?rahmatullah(i\s?wa\s?barakatuh)?|"
              r"as\s?salamu?\s?(alaikum|alaykum)|salam|salaam|slm|aslamualaikum)(\s+(wa\s+)?rahmatullah(i)?(\s+wa\s+barakatuh)?)?"),
    ("greeting", r"(hi+|hello+|hey+|heyy+|hiya|hola|yo|greetings|good\s(morning|afternoon|evening)|hi\s+there|hello\s+there|hey\s+there)"
                 r"(\s+(there|deenguide|again|everyone))?"),
    ("howareyou", r"(how\s+are\s+you(\s+doing)?|how\s+r\s+u|how\s+do\s+you\s+do|how\s+is\s+it\s+going|whats\s+up|what\s+s\s+up|sup)(\s+today)?"),
    ("thanks", r"(thanks|thank\s+you|thx|ty|jazak\s?allah(u)?(\s+khair(an)?)?|jazakallahu?\s?khair(an)?|shukran|thanks\s+a\s+lot|"
               r"thank\s+you\s+(so|very)\s+much|many\s+thanks)(\s+(deenguide|a\s+lot|so\s+much))?"),
    ("bye", r"(bye+|goodbye|good\s+night|see\s+you(\s+later)?|see\s+ya|take\s+care|allah\s+hafiz|khuda\s+hafiz|fi\s+amanillah)"),
    ("ack", r"(ok(ay)?|alright|cool|nice|great|got\s+it|i\s+see|hmm+|oh|ah+|sure|fine|good|awesome)"),
    ("about", r"(who\s+are\s+you|what\s+are\s+you|what\s+is\s+your\s+name|what\s+s\s+your\s+name|what\s+can\s+you\s+do|"
              r"what\s+do\s+you\s+do|how\s+do\s+you\s+work|help|can\s+you\s+help\s+me|are\s+you\s+a\s+bot|are\s+you\s+human)"),
]


def _normalize_chat(text: str) -> str:
    t = re.sub(r"[^\w\s]", " ", text.lower().replace("'", ""))   # drop punctuation/emoji, keep letters
    return re.sub(r"\s+", " ", t).strip()


def smalltalk_kind(text: str) -> str | None:
    """Return a kind only when the WHOLE message is small talk, so 'hi, what does the Quran say
    about patience?' is still treated as a real question."""
    t = _normalize_chat(text)
    if not t or len(t.split()) > 8:
        return None
    for kind, pattern in _SMALLTALK:
        if re.fullmatch(pattern, t):
            return kind
    return None
