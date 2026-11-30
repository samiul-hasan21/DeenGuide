"""Daily Ayah and Hadith: the same pair for everyone on a given day, drawn only from the curated collection.

Selection steps through ALL items with a fixed stride, so nothing repeats until every item has been shown,
and the same date always gives the same result (no storage, no randomness at request time)."""
import hashlib
from datetime import date, timedelta
from math import gcd

from . import content

PROMPTS = [
    "What is one small way you can act on this today?",
    "Which part of this speaks to what you are going through right now?",
    "What are you grateful for after reading this?",
    "Is there someone you could share this reminder with today?",
    "What would change if you remembered this every day this week?",
    "What does this ask of you, and what does it comfort you with?",
    "Is there a worry you can place in Allah's hands after reading this?",
    "How could this guide the way you treat the people around you?",
    "Which word or phrase stays with you most, and why?",
    "What is one habit this encourages you to start or restart?",
    "Think of a moment when this was true in your own life. What happened?",
    "What dua would you make after reflecting on this?",
]


def parse_day(text, default: date | None = None) -> date:
    """'YYYY-MM-DD' (from the browser's own clock) -> date; anything else -> default or the server's today."""
    try:
        return date.fromisoformat(str(text).strip()[:10])
    except Exception:
        return default or date.today()


def _stride(n: int) -> int:
    """A step coprime with n (near the golden ratio, so consecutive days look unrelated)."""
    a = max(1, int(n * 0.6180339887))
    while gcd(a, n) != 1:
        a += 1
    return a


def pick_index(day: date, n: int, kind: str) -> int:
    """index = (day * stride + offset) mod n. Because stride is coprime with n, ANY n consecutive days show every
    item exactly once (no repeats until all have been shown) and two consecutive days never show the same item."""
    offset = int(hashlib.sha256(kind.encode()).hexdigest()[:8], 16) % n
    return (day.toordinal() * _stride(n) + offset) % n


def daily_ayah(day: date) -> dict:
    verses = content.curated_quran()
    v = dict(verses[pick_index(day, len(verses), "ayah")])
    v["ref"] = content.quran_ref(v["surah"], v["ayah"])
    return v


MAX_DAILY_HADITH_CHARS = 1200


def eligible_hadith() -> list[dict]:
    """Hadith short enough to read at a glance (long story hadith live in the Stories tab)."""
    return [h for h in content.curated_hadith() if len(h["text"]) <= MAX_DAILY_HADITH_CHARS]


def daily_hadith(day: date) -> dict:
    items = eligible_hadith()
    return dict(items[pick_index(day, len(items), "hadith")])


def reflection_prompt(day: date) -> str:
    return PROMPTS[int(hashlib.sha256(f"prompt:{day.isoformat()}".encode()).hexdigest(), 16) % len(PROMPTS)]


def day_label(day: date, today: date | None = None) -> str:
    label = f"{day.strftime('%A')}, {day.day} {day.strftime('%B %Y')}"
    today = today or date.today()
    if day == today:
        return f"Today · {label}"
    if day == today - timedelta(days=1):
        return f"Yesterday · {label}"
    return label
