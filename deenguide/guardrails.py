"""Deterministic guardrails (Requirement 5). LLM-based safety check lives in graph.validate."""
import re
import unicodedata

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


def resolve_ids(used: list, evidence: list[dict]) -> list[str]:
    """Map whatever the model returned ('quran:2:153', '2:153', 'Quran 2:153') to real evidence IDs.
    Unknown values are dropped: a model can never cite something that was not retrieved."""
    out = []
    for raw in used or []:
        r = str(raw).strip().lower()
        if not r:
            continue
        for e in evidence:
            eid, cit = e["id"].lower(), e["citation"].lower()
            if r == eid or eid.endswith(":" + r) or (len(r) >= 5 and r in cit.replace(",", "")):
                if e["id"] not in out:
                    out.append(e["id"])
                break
    return out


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
    "imfine": "Alhamdulillah, I'm glad to hear that! 😊 What would you like to explore today?",
    "jazak": "Wa iyyak! May Allah reward you too. 😊 Feel free to ask another question anytime.",
    "thanks": "You're most welcome! 😊 Feel free to ask another question anytime.",
    "welcome": "😊 Happy to help. Ask me anything else about the Quran and Sunnah whenever you like.",
    "bye": "Allah hafiz! Take care, and come back anytime. 🌿",
    "apology": "No worries at all! 😊 What would you like to explore?",
    "compliment": "Thank you, that's kind of you! 😊 I'm glad it helps. Remember to check the sources shown, "
                  "and ask a qualified teacher about anything important.",
    "wellwish": "Thank you! Wishing you the best too. 😊",
    "eid": "Eid Mubarak to you and your family! Taqabbal Allahu minna wa minkum. 🌙",
    "ramadan": "Ramadan Mubarak! May Allah accept your fasting and prayers. 🌙",
    "jumuah": "Jumu'ah Mubarak! 🤲 May your Friday be full of blessings.",
    "scholar": "No, I'm not a scholar and I don't issue fatwas. I can show you verses and hadith from a "
               "verified collection on a topic, but for a ruling please ask a qualified scholar.",
    "creator": "I was built as a student project to help people explore the Quran and Sunnah with "
               "sources. I'm an AI assistant, not a scholar.",
    "bot": "I'm DeenGuide, an AI assistant, not a person. I look up verses and hadith in a verified "
           "collection and show you the sources, so you can check everything yourself.",
    "language": "Right now my answers and sources are in English (each verse and hadith also shows its "
                "Arabic text). More languages, such as Bangla, are a planned improvement.",
    "personal": "I'm an AI, so I don't have an age or a home. 😊 But I'm always here to help you explore "
                "the Quran and Sunnah.",
    "joke": "I'm much better with the Quran and Sunnah than with jokes! 😄 Ask me about a topic, or tell "
            "me how you're feeling.",
    "ask": "Of course, please go ahead. 😊 Ask me anything about the Quran and Sunnah, or tell me what's "
           "on your mind.",
    "about": ABOUT_REPLY,
    "dhikr": "May Allah bless you. 😊 If you'd like, ask me about a topic in the Quran or Sunnah.",
    "ack": "Sure! Whenever you're ready, ask me about a topic or tell me what's on your mind.",
    # Bangla (answers themselves are still in English)
    "salam_bn": "ওয়া আলাইকুমুস সালাম ওয়া রাহমাতুল্লাহ! 😊 আমি কীভাবে সাহায্য করতে পারি? কুরআন ও সুন্নাহর কোনো "
                "বিষয়ে প্রশ্ন করুন, অথবা আপনার মনের কথা বলুন। (আমার উত্তর বর্তমানে ইংরেজিতে।)",
    "greeting_bn": "হ্যালো! 😊 আমি DeenGuide। কুরআন ও সুন্নাহর কোনো বিষয়ে প্রশ্ন করুন, অথবা আপনার মনের কথা "
                   "বলুন। (আমার উত্তর বর্তমানে ইংরেজিতে।)",
    "howareyou_bn": "আলহামদুলিল্লাহ, আমি ভালো আছি, জিজ্ঞাসা করার জন্য ধন্যবাদ! 😊 আপনি কেমন আছেন? আজ কোন "
                    "বিষয়ে জানতে চান?",
    "imfine_bn": "আলহামদুলিল্লাহ, শুনে ভালো লাগলো! 😊 আজ কী নিয়ে জানতে চান?",
    "thanks_bn": "আপনাকে স্বাগতম! 😊 আরও কিছু জানতে চাইলে যেকোনো সময় প্রশ্ন করুন।",
    "bye_bn": "আল্লাহ হাফেজ! ভালো থাকবেন। 🌿 যেকোনো সময় আবার আসবেন।",
}

# Order matters: the first full match wins. Patterns run on text that is lower-cased with punctuation removed.
_SMALLTALK = [
    # ---- Bangla script
    ("salam_bn", r"((আস|আস্)?সালামু? ?(আলাইকুম|আলাইকুমুস সালাম)?|ওয়া ?আলাইকুম ?(আস|আস্)?সালাম|ওয়ালাইকুম ?(আস|আস্)?সালাম)"
                 r"( ওয়া ?রাহমাতুল্লাহি?( ওয়া ?বারাকাতুহ)?)?"),
    ("greeting_bn", r"(হ্যালো|হেলো|হাই|হেই|শুভ ?(সকাল|সন্ধ্যা|অপরাহ্ন|দুপুর))"),
    ("howareyou_bn", r"((আপনি|তুমি|তুই) )?কেমন (আছো|আছেন|আছ|আছিস|চলছে)( আপনি| তুমি)?|কী? খবর"),
    ("imfine_bn", r"(আমি )?(ভালো|ভাল) আছি|আলহামদুলিল্লাহ ভালো( আছি)?|ভালো"),
    ("thanks_bn", r"((অনেক|অসংখ্য) )?(ধন্যবাদ|শুকরিয়া|(জাযাকাল্লাহ|জাজাকাল্লাহ)(ু)?( ?খাইরান| ?খাইর)?)( আপনাকে)?"),
    ("bye_bn", r"(আল্লাহ|খোদা) ?(হাফেজ|হাফিজ|হাফেয)|বিদায|বিদায়|আবার দেখা হবে"),
    # ---- Romanised Bangla
    ("howareyou_bn", r"((apni|tumi|tui) )?kemon (acho|achen|aso|asen|ach|achis|achho|chalche|cholche)|ki (khobor|khabar|obostha)"),
    ("imfine_bn", r"(ami )?(bhalo|valo|bhalo ?ase|valo ?ase) (achi|asi)|alhamdulillah (bhalo|valo)( achi)?"),
    ("thanks_bn", r"(onek |ongkhno )?(dhonnobad|dhonyobad|dhanyabad|shukria|shukriya)"),
    ("bye_bn", r"(biday|allah hafez|khoda hafez)"),
    # ---- English / Arabic phrases
    ("salam", r"(assalamu?\s?(alaikum|alaykum|alaikom|alaykom)|assalamualaikum|asalamualaikum|asalamu alaikum|assalamu alaikum wa rahmatullah(i wa barakatuh)?|"
              r"as\s?salamu?\s?(alaikum|alaykum)|salam|salaam|slm|salam alaikum|salaam alaikum|assalamo alaikum|peace be upon you|"
              r"(wa|wa\s)?alaikum( as| us)?s?alam|walaikum( as| us)?s?alam|wa alaikum assalam wa rahmatullah(i wa barakatuh)?)"
              r"(\s+(wa\s+)?rahmatullah(i)?(\s+wa\s+barakatuh)?)?"),
    ("greeting", r"(hi+|hello+|helo+|hey+|heyy+|heya|hiya|hola|yo|howdy|greetings|good\s(morning|afternoon|evening)|morning|evening|"
                 r"hi\s+there|hello\s+there|hey\s+there|hello\s+hello|hi\s+hi)(\s+(there|deenguide|again|everyone|all))?"),
    ("howareyou", r"(how\s+are\s+(you|u)(\s+doing)?|how\s+r\s+u|how\s+do\s+you\s+do|how\s+is\s+it\s+going|hows\s+it\s+going|how\s+have\s+you\s+been|"
                  r"whats\s+up|what\s+s\s+up|sup|how\s+was\s+your\s+day|how\s+is\s+your\s+day|how\s+are\s+things)(\s+today)?"),
    ("imfine", r"(i\s+am|i\s+m|im)\s+(fine|good|well|great|okay|ok|doing\s+(good|well|great))(\s+(thanks|thank\s+you|and\s+you|alhamdulillah))*|"
               r"(fine|good|well|great)\s+(thanks|thank\s+you|and\s+you)|alhamdulillah\s+(i\s+am\s+|im\s+)?(fine|good|well)|doing\s+(good|well|great)|not\s+bad|all\s+good"),
    ("jazak", r"(jazak\s?allah(u)?(\s+khair(an)?|\s+khayr(an)?)?|jazakallahu?\s?(khair|khayr)(an)?|jazak\s?umullah(\s+khair(an)?)?|"
              r"jazakum\s?allah(u)?(\s+khair(an)?)?|may\s+allah\s+reward\s+you|barak\s?allah(u)?\s+(feek|fik|feeki|fiki|feekum))"),
    ("thanks", r"(thanks|thank\s+you|thank\s+u|thx|ty|tysm|thanks\s+a\s+lot|thank\s+you\s+(so|very)\s+much|thanks\s+so\s+much|many\s+thanks|"
               r"much\s+appreciated|appreciate\s+it|i\s+appreciate\s+it|shukran(\s+jazilan)?)(\s+(a\s+lot|so\s+much|very\s+much|again))?"),
    ("welcome", r"(you\s+are\s+welcome|youre\s+welcome|you\s+re\s+welcome|no\s+problem|np|anytime|no\s+worries|my\s+pleasure)"),
    ("bye", r"(bye+(\s+bye)?|goodbye|good\s+night|goodnight|see\s+you(\s+(later|tomorrow|soon))?|see\s+ya|take\s+care|allah\s+hafiz|allah\s+hafez|khuda\s+hafiz|"
            r"fi\s+amanillah|talk\s+(to\s+you\s+)?later|ttyl|gtg|got\s+to\s+go|i\s+have\s+to\s+go|i\s+(must|need\s+to)\s+go|i\s+am\s+leaving|peace\s+out)"),
    ("apology", r"(sorry|i\s+am\s+sorry|i\s+m\s+sorry|im\s+sorry|my\s+bad|apologies|sorry\s+about\s+that|oops|oh\s+sorry|sorry\s+sir)"),
    ("compliment", r"(good\s+job|well\s+done|great\s+job|nice\s+work|great\s+work|good\s+work|you\s+(are|re)\s+(great|amazing|awesome|helpful|smart|good|kind|the\s+best)|"
                   r"i\s+love\s+you|love\s+you|love\s+u|i\s+like\s+you|good\s+bot|this\s+is\s+(great|helpful|amazing|useful|nice)|very\s+helpful|so\s+helpful|"
                   r"love\s+this\s+app|nice\s+app|great\s+app|wow)"),
    ("wellwish", r"(good\s+luck|best\s+of\s+luck|all\s+the\s+best|best\s+wishes|have\s+a\s+(nice|good|great|blessed)\s+day)"),
    ("eid", r"(eid\s+mubarak|happy\s+eid|eid\s+(al|ul)\s+(fitr|adha)\s+mubarak|eid\s+saeed|eid\s+mubarak\s+to\s+you)"),
    ("ramadan", r"(ramadan\s+(mubarak|kareem)|ramazan\s+(mubarak|kareem)|happy\s+ramadan|blessed\s+ramadan)"),
    ("jumuah", r"(jumu?ah\s+mubarak|jumm?a\s+mubarak|jummah\s+mubarak|friday\s+mubarak|blessed\s+friday)"),
    ("scholar", r"(are\s+you\s+(a|an)\s+(scholar|sheikh|shaykh|imam|mufti|alim|ustaz|moulana|maulana)|can\s+you\s+(give|issue)\s+(me\s+)?(a\s+)?fatwa(s)?|do\s+you\s+(give|issue)\s+fatwa(s)?)"),
    ("creator", r"(who\s+(made|created|built|developed|designed|programmed|owns)\s+you|who\s+is\s+your\s+(developer|creator|maker|owner)|who\s+is\s+behind\s+you)"),
    ("bot", r"(are\s+you\s+(a\s+)?(bot|robot|real|human|person|ai|chatgpt|gpt|a\s+machine|an\s+ai)|is\s+this\s+a\s+bot|am\s+i\s+talking\s+to\s+(a\s+)?(bot|human|person|ai))"),
    ("language", r"((do\s+you\s+(speak|know|understand)|can\s+you\s+(speak|talk|understand|answer\s+in|reply\s+in)|speak|reply\s+in|answer\s+in)\s+(in\s+)?"
                 r"(bangla|bengali|arabic|urdu|hindi|english|another\s+language|other\s+languages)(\s+(please|language))?)"),
    ("personal", r"(how\s+old\s+are\s+you|what\s+is\s+your\s+age|where\s+are\s+you\s+from|where\s+do\s+you\s+live|where\s+do\s+you\s+stay)"),
    ("joke", r"(tell\s+(me\s+)?a\s+joke|say\s+something\s+funny|make\s+me\s+laugh|do\s+you\s+know\s+any\s+jokes)"),
    ("ask", r"(can\s+i\s+ask(\s+you)?(\s+(something|a\s+question|one\s+thing))?|may\s+i\s+ask(\s+(something|a\s+question))?|i\s+have\s+a\s+question|"
            r"i\s+want\s+to\s+ask(\s+something)?|can\s+you\s+help(\s+me)?|i\s+need\s+(your\s+)?help|need\s+help|can\s+i\s+talk\s+to\s+you|can\s+we\s+talk|let\s+s\s+talk|lets\s+talk)"),
    ("about", r"(who\s+are\s+you|what\s+are\s+you|what\s+is\s+your\s+name|what\s+s\s+your\s+name|whats\s+your\s+name|your\s+name|what\s+should\s+i\s+call\s+you|"
              r"what\s+can\s+you\s+do|what\s+do\s+you\s+do|how\s+do\s+you\s+work|what\s+do\s+you\s+know|what\s+is\s+deenguide|tell\s+me\s+about\s+(yourself|you)|"
              r"introduce\s+yourself|what\s+is\s+your\s+purpose|help|how\s+can\s+you\s+help(\s+me)?|what\s+can\s+i\s+ask(\s+you)?)"),
    ("dhikr", r"(masha\s?allah|mashallah|sub\s?han\s?allah|subhanallah|alhamdulillah|allahu\s+akbar|a+me+n|amin|in\s?sha\s?allah|inshallah|astaghfirullah|la\s+ilaha\s+illallah|bismillah)"),
    ("ack", r"(ok(ay)?|alright|all\s+right|cool|nice|great|awesome|got\s+it|i\s+see|understood|noted|hmm+|oh|ah+|sure|fine|good|right|true|yes|yeah|yep|yup|no|nope|nah|maybe)"),
]
_COMPILED = [(kind, re.compile(unicodedata.normalize("NFC", pat))) for kind, pat in _SMALLTALK]
_LEAD_FILLERS = {"ok", "okay", "alright", "yes", "yeah", "yep", "oh", "ah", "hmm", "well", "so", "um", "uh"}
_TRAIL_FILLERS = {"bro", "brother", "sis", "sister", "sir", "dear", "friend", "buddy", "mate", "please", "pls", "plz",
                  "deenguide", "everyone", "guys", "brothers"}


def _normalize_chat(text: str) -> str:
    """Lower-case, drop punctuation/emoji but KEEP letters and combining marks (Bangla vowel signs, Arabic harakat)."""
    t = unicodedata.normalize("NFC", text).lower().replace("'", "").replace("’", "")
    t = "".join(c if (c.isspace() or unicodedata.category(c)[0] in "LMN") else " " for c in t)
    return re.sub(r"\s+", " ", t).strip()


def _candidates(t: str):
    words = t.split()
    seen = []
    def add(ws):
        s = " ".join(ws)
        if s and s not in seen:
            seen.append(s)
    add(words)
    lead = words[1:] if words and words[0] in _LEAD_FILLERS else words
    add(lead)
    trail = words[:-1] if words and words[-1] in _TRAIL_FILLERS else words
    add(trail)
    add(lead[:-1] if lead and lead[-1] in _TRAIL_FILLERS else lead)
    return seen


def smalltalk_kind(text: str) -> str | None:
    """Return a kind only when the WHOLE message is small talk, so 'hi, what does the Quran say
    about patience?' is still treated as a real question."""
    t = _normalize_chat(text or "")
    if not t or len(t.split()) > 9:
        return None
    for cand in _candidates(t):
        for kind, rx in _COMPILED:
            if rx.fullmatch(cand):
                return kind
    return None
