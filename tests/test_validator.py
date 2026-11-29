from collections import defaultdict

import pytest
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import EV, FakeTool, ask, stubs  # noqa: F401  (stubs is a fixture)
from deenguide import graph, guardrails, llm
from deenguide.schemas import FinalAnswer, SafetyCheck

HADITH = {"id": "hadith:sahih-muslim:2999", "source_type": "hadith", "citation": "Sahih Muslim, Hadith 2999",
          "text": "t", "arabic": "", "extra": {}}


@pytest.mark.parametrize("raw,expected", [
    (["quran:2:153"], ["quran:2:153"]),
    (["2:153"], ["quran:2:153"]),                    # bare reference
    (["Quran 2:153"], ["quran:2:153"]),              # citation-style
    (["QURAN:2:153"], ["quran:2:153"]),              # case
    (["2999"], ["hadith:sahih-muslim:2999"]),        # hadith number
    (["quran:9:9", "1", ""], []),                    # invented / too short / empty are dropped
    (["quran:2:153", "2:153"], ["quran:2:153"]),     # no duplicates
    ([], []), (None, []),
])
def test_resolve_ids(raw, expected):
    assert guardrails.resolve_ids(raw, [EV, HADITH]) == expected


def sequenced(monkeypatch, base, **sequences):
    """Make llm.structured return a different output on each successive call for given schemas."""
    counts, calls = defaultdict(int), defaultdict(int)

    def structured(schema):
        def f(_):
            calls[schema] += 1
            seq = sequences.get(schema.__name__)
            if seq is None:
                return base[schema]
            i = counts[schema]; counts[schema] += 1
            return seq[min(i, len(seq) - 1)]
        return RunnableLambda(f)
    monkeypatch.setattr(llm, "structured", structured)
    return calls


@pytest.fixture
def g(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([EV]) for c in ("quran", "hadith", "reference_docs")})
    return graph.build_chat_graph(MemorySaver()), stubs


def answer(text, ids=("quran:2:153",)):
    return FinalAnswer(explanation=text, used_evidence_ids=list(ids), confidence=.8)


def test_wrong_id_format_no_longer_withholds(g, monkeypatch):
    graph_, base = g
    sequenced(monkeypatch, base, FinalAnswer=[answer("Patience is encouraged.", ids=("2:153",))])
    r = ask(graph_, "I feel anxious")["final_text"]
    assert "Patience is encouraged." in r and "withheld" not in r and "Quran 2:153" in r


def test_no_usable_ids_still_explains_and_cites_graded_evidence(g, monkeypatch):
    graph_, base = g
    sequenced(monkeypatch, base, FinalAnswer=[answer("Patience is encouraged.", ids=("made-up", "nonsense"))])
    r = ask(graph_, "I feel anxious")["final_text"]
    assert "Patience is encouraged." in r and "withheld" not in r and "Quran 2:153" in r


def test_flagged_first_then_accepted_on_retry(g, monkeypatch):
    graph_, base = g
    calls = sequenced(monkeypatch, base,
                      FinalAnswer=[answer("Draft with a stray claim."), answer("Gentle supported version.")],
                      SafetyCheck=[SafetyCheck(has_unsupported_claims=True, issues=["stray claim"]),
                                   SafetyCheck(has_unsupported_claims=False)])
    r = ask(graph_, "I feel anxious")["final_text"]
    assert "Gentle supported version." in r and "stray claim" not in r and "withheld" not in r
    assert calls[FinalAnswer] == 2 and calls[SafetyCheck] == 2


def test_invented_verse_number_triggers_retry(g, monkeypatch):
    graph_, base = g
    calls = sequenced(monkeypatch, base,
                      FinalAnswer=[answer("See also 9:99 for more."), answer("Clean explanation.")])
    r = ask(graph_, "I feel anxious")["final_text"]
    assert "Clean explanation." in r and "9:99" not in r and calls[FinalAnswer] == 2


def test_still_unsafe_after_retry_is_withheld_but_evidence_is_shown(g, monkeypatch):
    graph_, base = g
    calls = sequenced(monkeypatch, base,
                      SafetyCheck=[SafetyCheck(has_unsupported_claims=True, issues=["bad"])])
    r = ask(graph_, "I feel anxious")["final_text"]
    assert "withheld" in r and "Quran 2:153" in r and "Patience is encouraged." not in r
    assert calls[FinalAnswer] == 2                        # exactly one retry, no infinite loop


def test_clean_answer_makes_no_extra_calls(g, monkeypatch):
    graph_, base = g
    calls = sequenced(monkeypatch, base)
    ask(graph_, "I feel anxious")
    assert calls[FinalAnswer] == 1 and calls[SafetyCheck] == 1
