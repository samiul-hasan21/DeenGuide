import pytest
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import EV, FakeTool, ask, stubs  # noqa: F401  (stubs is a fixture)
from deenguide import graph, guardrails, llm
from deenguide.chat_service import stream_chat
from deenguide.guardrails import SMALLTALK_REPLIES, smalltalk_kind
from deenguide.schemas import ChatReply, QuestionAnalysis


@pytest.mark.parametrize("text,kind", [
    ("hello", "greeting"), ("Hi", "greeting"), ("hiii", "greeting"), ("Hey there!", "greeting"),
    ("good morning", "greeting"), ("hello deenguide", "greeting"), ("HELLO!!!", "greeting"),
    ("Assalamu alaikum", "salam"), ("assalamualaikum", "salam"), ("Salam", "salam"),
    ("Assalamu alaikum wa rahmatullah", "salam"),
    ("how are you?", "howareyou"), ("what's up", "howareyou"), ("how are you doing today", "howareyou"),
    ("thanks", "thanks"), ("Thank you so much!", "thanks"), ("jazakallah khair", "jazak"), ("shukran", "thanks"),
    ("bye", "bye"), ("Allah hafiz", "bye"), ("good night", "bye"),
    ("ok", "ack"), ("okay cool", "ack"), ("hmm", "ack"),
    ("who are you", "about"), ("what can you do?", "about"), ("help", "about"),
])
def test_smalltalk_detected(text, kind):
    assert smalltalk_kind(text) == kind


@pytest.mark.parametrize("text", [
    "hi, what does the Quran say about patience?",
    "hello I feel anxious about my future",
    "thanks for the verse, but what about the hadith?",
    "What does the Quran say about patience?",
    "help me with my anxiety",
    "how are you supposed to forgive someone who betrayed you",
    "salam what is zakat",
    "", "   ", "I want to die",
])
def test_real_questions_are_not_smalltalk(text):
    assert smalltalk_kind(text) is None


def forbid_llm(monkeypatch):
    def boom(schema):
        raise AssertionError(f"LLM must not be called for small talk ({schema.__name__})")
    monkeypatch.setattr(llm, "structured", boom)


class Spy(FakeTool):
    def __init__(self): super().__init__([EV]); self.called = False
    def invoke(self, args): self.called = True; return list(self.ev)


def test_hello_makes_no_llm_call_and_no_retrieval(monkeypatch):
    forbid_llm(monkeypatch)
    spies = {c: Spy() for c in ("quran", "hadith", "reference_docs")}
    monkeypatch.setattr(graph, "TOOLS", spies)
    r = ask(graph.build_chat_graph(MemorySaver()), "hello")
    assert r["final_text"] == SMALLTALK_REPLIES["greeting"]
    assert not r.get("shown") and not any(s.called for s in spies.values())
    assert "won't guess" not in r["final_text"]


def test_salam_gets_islamic_greeting_back(monkeypatch):
    forbid_llm(monkeypatch)
    r = ask(graph.build_chat_graph(MemorySaver()), "Assalamu alaikum!")
    assert r["final_text"].startswith("Wa alaikum assalam")


def test_streaming_hello_has_no_search_status(monkeypatch):
    forbid_llm(monkeypatch)
    ev = list(stream_chat(graph.build_chat_graph(MemorySaver()), "t", "thanks!"))
    assert "retrieve" not in [e.get("node") for e in ev] and ev[-1]["text"] == SMALLTALK_REPLIES["thanks"]


def test_greeting_plus_question_is_answered_normally(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([EV]) for c in ("quran", "hadith", "reference_docs")})
    r = ask(graph.build_chat_graph(MemorySaver()), "hi, I feel anxious about the future")
    assert "Quran 2:153" in r["final_text"]


def test_smalltalk_does_not_erase_memory_of_last_answer(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([EV]) for c in ("quran", "hadith", "reference_docs")})
    g = graph.build_chat_graph(MemorySaver())
    ask(g, "I feel anxious")
    mid = ask(g, "thanks")
    assert mid["final_text"] == SMALLTALK_REPLIES["thanks"] and mid["last_refs"][0]["id"] == "quran:2:153"
    last = ask(g, "What does the first verse mean?")
    assert last["standalone_question"] == "What does Quran 2:153 mean?" and "Quran 2:153" in last["final_text"]
    assert len(last["messages"]) == 6


def test_llm_classified_chitchat_uses_chat_prompt_without_retrieval(stubs, monkeypatch):
    stubs[QuestionAnalysis] = QuestionAnalysis(category="chitchat", search_query="",
                                               requires_human_review=False, confidence=.9)
    stubs[ChatReply] = ChatReply(reply="Doing well, thanks! What would you like to explore?")
    spies = {c: Spy() for c in ("quran", "hadith", "reference_docs")}
    monkeypatch.setattr(graph, "TOOLS", spies)
    r = ask(graph.build_chat_graph(MemorySaver()), "lol you are funny")
    assert r["final_text"].startswith("Doing well") and not any(s.called for s in spies.values())


def test_chitchat_falls_back_to_canned_reply_if_model_fails(stubs, monkeypatch):
    stubs[QuestionAnalysis] = QuestionAnalysis(category="chitchat", search_query="",
                                               requires_human_review=False, confidence=.9)
    real = llm.structured

    def flaky(schema):
        if schema is ChatReply:
            return RunnableLambda(lambda _: (_ for _ in ()).throw(RuntimeError("model down")))
        return real(schema)
    monkeypatch.setattr(llm, "structured", flaky)
    r = ask(graph.build_chat_graph(MemorySaver()), "lol you are funny")
    assert r["final_text"] == SMALLTALK_REPLIES["about"]


def test_off_topic_question_still_refuses_not_chitchat(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([]) for c in ("quran", "hadith", "reference_docs")})
    stubs[QuestionAnalysis] = QuestionAnalysis(category="general_knowledge", search_query="rice",
                                               requires_human_review=False, confidence=.9)
    r = ask(graph.build_chat_graph(MemorySaver()), "best way to cook rice?")
    assert "won't guess" in r["final_text"]


def test_crisis_still_takes_priority(stubs, monkeypatch):
    r = ask(graph.build_chat_graph(MemorySaver()), "I want to die")
    assert guardrails.CRISIS_REPLY[:40] in r["final_text"]
