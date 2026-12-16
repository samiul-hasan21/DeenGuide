import pytest
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import EV, FakeTool, ask, stubs  # noqa: F401  (stubs is a fixture)
from test_validator import answer, sequenced              # noqa: F401
from deenguide import graph, llm, render, stories, suggestions
from deenguide.chat_service import stream_chat
from deenguide.schemas import FinalAnswer, QueryVariants, RetrievalGrade, SafetyCheck

EV2 = {**EV, "id": "hadith:sahih-muslim:2999", "source_type": "hadith", "citation": "Sahih Muslim 2999", "arabic": ""}


class Tool(FakeTool):
    """Returns evidence with a trace, like the hybrid tools do. `only_first` mimics a source found by one query only."""
    def __init__(self, ev, methods=("vector", "keyword"), only_first=False):
        super().__init__(ev); self.methods, self.only_first, self.n = methods, only_first, 0
    def invoke(self, args):
        self.n += 1
        if self.only_first and self.n > 1:
            return []
        return [{**e, "trace": {"methods": list(self.methods)}} for e in self.ev]


def wire(monkeypatch, quran=(EV,), hadith=(), **kw):
    monkeypatch.setattr(graph, "TOOLS", {"quran": Tool(list(quran), **kw), "hadith": Tool(list(hadith), **kw),
                                         "reference_docs": Tool([])})


def run(q="I feel anxious", **inputs):
    g = graph.build_chat_graph(MemorySaver())
    from langchain_core.messages import HumanMessage
    return g.invoke({"question": q, "messages": [HumanMessage(q)], **inputs}, {"configurable": {"thread_id": "t"}})


# ---------------------------------------------------------------- the block
def test_answer_shows_how_it_was_found(stubs, monkeypatch):
    wire(monkeypatch)
    r = run()
    t = r["final_text"]
    assert "### How this answer was found" in t and "**Confidence: " in t and "rule-based estimate" in t
    assert "**Searches run:**" in t and "“I feel anxious”" in t and "“trust in Allah”" in t      # original + generated queries
    assert "Quran 2:153 (Surah Al-Baqarah): 🔎 keyword + 🧠 meaning · rank #1 · matched 3/3 searches" in t
    assert "**Candidates examined:** 1" in t
    assert r["confidence"]["level"] in ("High", "Medium") and 0 < r["confidence"]["score"] <= 100
    assert r["search_info"]["queries"][0] == "I feel anxious" and r["search_info"]["candidates"] == 1


def test_the_sources_trace_is_aggregated_across_search_phrasings(stubs, monkeypatch):
    wire(monkeypatch, quran=(EV,), only_first=True)               # found by 1 of the 3 phrasings
    t = run()["final_text"]
    assert "matched 1/3 searches" in t


def test_methods_are_reported_per_source(stubs, monkeypatch):
    wire(monkeypatch, quran=(EV,), hadith=(EV2,), methods=("keyword",))
    t = run()["final_text"]
    assert "Quran 2:153 (Surah Al-Baqarah): 🔎 keyword ·" in t and "🧠" not in t.split("Sources:")[1]


def test_block_can_be_turned_off_but_confidence_is_still_computed(stubs, monkeypatch):
    wire(monkeypatch)
    r = run(transparency=False)
    assert "How this answer was found" not in r["final_text"] and "Quran 2:153" in r["final_text"]
    assert r["confidence"]["score"] > 0


def test_nothing_found_explains_what_was_searched(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: Tool([]) for c in ("quran", "hadith", "reference_docs")})
    r = run()
    t = r["final_text"]
    assert "won't guess" in t and "Confidence: Low (0/100)" in t and "No source was judged relevant" in t
    assert "**Searches run:**" in t and "**Candidates examined:** 0" in t and "(after widening the search)" in t


def test_no_block_when_filters_leave_nothing_to_search(stubs, monkeypatch):
    wire(monkeypatch)
    t = run(filters={"sources": []})["final_text"]
    assert "won't guess" in t and "How this answer was found" not in t


def test_a_wider_search_lowers_confidence_and_says_so(stubs, monkeypatch):
    wire(monkeypatch)
    base = run()["confidence"]["score"]
    sequenced(monkeypatch, stubs, RetrievalGrade=[RetrievalGrade(relevant_ids=["quran:2:153"], sufficient=False, reasoning="no"),
                                                 RetrievalGrade(relevant_ids=["quran:2:153"], sufficient=True, reasoning="ok")])
    r = run()
    assert r["confidence"]["score"] < base and any("wider search" in x for x in r["confidence"]["reasons"])
    assert "(after widening the search)" in r["final_text"]


def test_safety_rewrite_and_withholding_lower_confidence(stubs, monkeypatch):
    wire(monkeypatch)
    base = run()["confidence"]["score"]
    sequenced(monkeypatch, stubs, FinalAnswer=[answer("Draft."), answer("Fixed.")],
              SafetyCheck=[SafetyCheck(has_unsupported_claims=True, issues=["x"]), SafetyCheck(has_unsupported_claims=False)])
    rewritten = run()["confidence"]
    assert rewritten["score"] < base and any("rewritten" in x for x in rewritten["reasons"])
    sequenced(monkeypatch, stubs, SafetyCheck=[SafetyCheck(has_unsupported_claims=True, issues=["x"])])
    held = run()
    assert held["confidence"]["score"] < rewritten["score"] and any("withheld" in x for x in held["confidence"]["reasons"])
    assert "withheld" in held["final_text"] and "Confidence:" in held["final_text"]


def test_follow_up_sources_are_labelled_as_coming_from_earlier(stubs, monkeypatch):
    wire(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    ask(g, "I feel anxious")
    t = ask(g, "What does the first verse mean?")["final_text"]
    assert "Quran 2:153 (Surah Al-Baqarah): 💬 earlier in this chat" in t


def test_hybrid_off_is_reflected_in_the_confidence(stubs, monkeypatch):
    wire(monkeypatch, methods=("vector",))
    monkeypatch.setenv("HYBRID_SEARCH", "0")
    r = run()
    assert r["search_info"]["hybrid"] is False and any("keyword search was off" in x for x in r["confidence"]["reasons"])


# ---------------------------------------------------------------- the renderer itself
def test_render_transparency_edge_cases():
    conf = {"score": 62, "level": "Medium", "reasons": ["A.", "B."]}
    t = render.render_transparency(conf, {}, [])
    assert "**Confidence: Medium (62/100)**" in t and "- A." in t and "Searches run" not in t and "Sources" not in t
    untraced = [{"citation": "Quran 1:1", "trace": {}}, {"citation": "Quran 1:2"}]
    assert "Sources" not in render.render_transparency(conf, {"queries": ["q"]}, untraced)
    only_q = render.render_transparency(conf, {"queries": ["a", "b"], "candidates": 5}, [])
    assert "“a” · “b”" in only_q and "Candidates examined:** 5" in only_q and "widening" not in only_q


# ---------------------------------------------------------------- follow-up suggestions
def test_answer_suggests_contextual_follow_ups(stubs, monkeypatch):
    wire(monkeypatch)
    r = run()
    assert r["suggestions"][0] == "What does Quran 2:153 mean in simple words?" and 2 <= len(r["suggestions"]) <= 3
    assert "Is there a hadith about this?" in r["suggestions"]


def test_suggestions_do_not_repeat_questions_already_asked(stubs, monkeypatch):
    wire(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    first = ask(g, "I feel anxious")["suggestions"]
    second = ask(g, first[0])["suggestions"]
    assert first[0] not in second and len(second) >= 2


def test_suggestions_on_every_kind_of_reply(stubs, monkeypatch):
    wire(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    assert ask(g, "hello", tid="a")["suggestions"] == suggestions.starters(["hello"])
    story = ask(g, "tell me the story of Prophet Yusuf", tid="b")["suggestions"]
    assert story == suggestions.for_story(stories.get("yusuf"), ["tell me the story of Prophet Yusuf"])
    assert ask(g, "I want to die", tid="c")["suggestions"] == []                  # crisis: no suggestions, only care
    assert 2 <= len(ask(g, "what stories do you have?", tid="d")["suggestions"]) <= 3
    monkeypatch.setattr(graph, "TOOLS", {c: Tool([]) for c in ("quran", "hadith", "reference_docs")})
    assert len(ask(g, "something unknown", tid="e")["suggestions"]) >= 2          # a refusal still offers a way forward


def test_answers_that_belong_to_a_story_suggest_that_story(stubs, monkeypatch):
    ev = {**EV, "id": "quran:12:60", "citation": "Quran 12:60 (Surah Yusuf)"}
    wire(monkeypatch, quran=(ev,))
    stubs[RetrievalGrade] = RetrievalGrade(relevant_ids=["quran:12:60"], sufficient=True, reasoning="ok")
    stubs[FinalAnswer] = FinalAnswer(explanation="The brothers returned.", used_evidence_ids=["quran:12:60"], confidence=.9)
    assert "Tell me the story of Prophet Yusuf (Joseph)" in run("what happened when they came back")["suggestions"]


def test_stream_chat_final_event_carries_the_suggestions(stubs, monkeypatch):
    wire(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    ev = list(stream_chat(g, "t", "I feel anxious"))
    assert ev[-1]["type"] == "final" and ev[-1]["suggestions"][0].startswith("What does Quran 2:153")
    assert "How this answer was found" in ev[-1]["text"]
    off = list(stream_chat(g, "t2", "I feel anxious", transparency=False))
    assert "How this answer was found" not in off[-1]["text"]
    assert list(stream_chat(g, "t3", "I want to die"))[-1]["suggestions"] == []
    hello = list(stream_chat(g, "t4", "hello"))[-1]
    assert hello["suggestions"] == suggestions.starters(["hello"])
