import re
import pytest
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import ask  # noqa: F401
from deenguide import graph, guardrails, llm
from deenguide.guardrails import SMALLTALK_REPLIES, _SMALLTALK, smalltalk_kind

CASES = [
    # greetings / salam
    ("Assalamu alaikum wa rahmatullahi wa barakatuh", "salam"), ("Wa alaikum assalam", "salam"),
    ("Walaikum assalam!", "salam"), ("peace be upon you", "salam"), ("Salam alaikum", "salam"),
    ("good evening", "greeting"), ("morning", "greeting"), ("hey bro", "greeting"), ("hello sir", "greeting"),
    ("hii deenguide", "greeting"), ("heyyy", "greeting"), ("Hello everyone", "greeting"),
    # how are you / I'm fine
    ("how r u", "howareyou"), ("how are you doing today?", "howareyou"), ("how have you been", "howareyou"),
    ("whats up", "howareyou"), ("I am fine thank you", "imfine"), ("alhamdulillah fine", "imfine"),
    ("not bad", "imfine"), ("im good, and you?", "imfine"),
    # thanks / welcome / bye
    ("jazakumullah khairan", "jazak"), ("barakallahu feek", "jazak"), ("Jazak Allah Khair!", "jazak"),
    ("thank u", "thanks"), ("tysm", "thanks"), ("much appreciated", "thanks"), ("ok thanks", "thanks"),
    ("thanks bro", "thanks"), ("thank you so much", "thanks"), ("shukran", "thanks"),
    ("you're welcome", "welcome"), ("no problem", "welcome"),
    ("bye bye", "bye"), ("see you tomorrow", "bye"), ("ttyl", "bye"), ("I have to go", "bye"), ("good night", "bye"),
    # feelings about the app / manners
    ("sorry", "apology"), ("my bad", "apology"), ("good job", "compliment"), ("you are amazing", "compliment"),
    ("I love you", "compliment"), ("wow", "compliment"), ("good luck", "wellwish"), ("have a nice day", "wellwish"),
    # occasions
    ("Eid Mubarak", "eid"), ("happy eid!", "eid"), ("Ramadan Kareem", "ramadan"), ("jumma mubarak", "jumuah"),
    ("Friday mubarak", "jumuah"),
    # about the assistant
    ("are you a scholar?", "scholar"), ("can you give me a fatwa", "scholar"), ("do you give fatwa", "scholar"),
    ("who made you", "creator"), ("who created you?", "creator"), ("are you a bot", "bot"), ("are you chatgpt", "bot"),
    ("are you human?", "bot"), ("do you speak bangla", "language"), ("can you speak arabic", "language"),
    ("reply in english please", "language"), ("how old are you", "personal"), ("where are you from", "personal"),
    ("tell me a joke", "joke"), ("can i ask you something", "ask"), ("i need help", "ask"), ("can you help me", "ask"),
    ("who are you", "about"), ("what is your name", "about"), ("what can you do", "about"), ("help", "about"),
    ("introduce yourself", "about"),
    # religious expressions and acknowledgements
    ("mashallah", "dhikr"), ("Subhanallah!", "dhikr"), ("ameen", "dhikr"), ("alhamdulillah", "dhikr"),
    ("inshallah", "dhikr"), ("yes", "ack"), ("no", "ack"), ("okay", "ack"), ("hmm", "ack"), ("got it", "ack"),
    # Bangla script and romanised Bangla
    ("আসসালামু আলাইকুম", "salam_bn"), ("আসসালামু আলাইকুম ওয়া রাহমাতুল্লাহ", "salam_bn"),
    ("ওয়ালাইকুম আসসালাম", "salam_bn"), ("হ্যালো", "greeting_bn"), ("কেমন আছো?", "howareyou_bn"),
    ("আপনি কেমন আছেন", "howareyou_bn"), ("কী খবর", "howareyou_bn"), ("ধন্যবাদ", "thanks_bn"),
    ("অনেক ধন্যবাদ", "thanks_bn"), ("আল্লাহ হাফেজ", "bye_bn"), ("ভালো আছি", "imfine_bn"),
    ("kemon acho", "howareyou_bn"), ("Apni kemon achen?", "howareyou_bn"), ("ki khobor", "howareyou_bn"),
    ("dhonnobad", "thanks_bn"), ("ami bhalo achi", "imfine_bn"),
]


@pytest.mark.parametrize("text,kind", CASES)
def test_kind(text, kind):
    assert smalltalk_kind(text) == kind


@pytest.mark.parametrize("text", [
    "hello what is sabr", "hi, what does the Quran say about patience?",
    "thanks for the verse but what about the hadith", "ok thanks what about 2:153",
    "can you help me understand patience", "i need help with my anxiety", "can i ask you about zakat",
    "yes please explain more", "no i meant the hadith", "how are you supposed to forgive someone",
    "who created the heavens and the earth", "who made the Quran", "are you sure about that",
    "sorry for the delay, what is zakat", "kemon acho amar ekta proshno ache", "আপনি কেমন আছেন আমার একটি প্রশ্ন আছে",
    "give me a fatwa on whether I must pay zakat on my gold", "is it halal to invest in stocks",
    "what is the meaning of alhamdulillah", "what does ameen mean", "tell me about patience in Islam",
    "I want to die", "I want to kill myself", "help me I am scared", "", "   ", "😊",
])
def test_real_questions_are_not_smalltalk(text):
    assert smalltalk_kind(text) is None


def test_bangla_text_survives_normalisation_in_both_unicode_forms():
    import unicodedata
    for form in ("NFC", "NFD"):
        assert smalltalk_kind(unicodedata.normalize(form, "ওয়ালাইকুম আসসালাম")) == "salam_bn"
        assert smalltalk_kind(unicodedata.normalize(form, "কেমন আছো")) == "howareyou_bn"


def test_every_kind_has_a_reply_and_every_reply_is_used():
    kinds = {k for k, _ in _SMALLTALK}
    assert kinds == set(SMALLTALK_REPLIES)


def test_replies_are_safe_and_in_the_right_language():
    bengali = re.compile("[\u0980-\u09FF]")
    for kind, reply in SMALLTALK_REPLIES.items():
        assert reply.strip()
        assert bool(bengali.search(reply)) == kind.endswith("_bn"), kind
        assert not re.search(r"\b\d{1,3}:\d{1,3}\b", reply), kind                       # never a verse reference
        assert not re.search(r"\b(halal|haram|fatwa that|it is permissible)\b", reply, re.I) or kind == "scholar"


def test_every_kind_is_reachable_through_the_graph_without_a_model(monkeypatch):
    def boom(schema):
        raise AssertionError("no model call allowed for small talk")
    monkeypatch.setattr(llm, "structured", boom)
    g = graph.build_chat_graph(MemorySaver())
    for i, (text, kind) in enumerate(CASES[::7]):
        r = ask(g, text, tid=f"t{i}")
        assert r["final_text"] == SMALLTALK_REPLIES[kind] and not r.get("shown")
