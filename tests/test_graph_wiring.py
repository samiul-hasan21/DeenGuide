"""Graph wiring with stubbed LLM + retrieval (no API keys, no model downloads)."""
import pytest
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from deenguide import admin_graph, graph, llm, retrieval
from deenguide.schemas import *

EV = {"id": "quran:2:153", "source_type": "quran", "citation": "Quran 2:153 (Surah Al-Baqarah)",
      "text": "Indeed, Allah is with the patient.", "arabic": "AR", "extra": {}}


class FakeTool:
    def __init__(self, ev): self.ev = ev
    def invoke(self, args): return list(self.ev)


@pytest.fixture
def stubs(monkeypatch):
    out = {
        QuestionAnalysis: QuestionAnalysis(category="emotional_support", search_query="patience",
                                           requires_human_review=False, confidence=.9),
        QueryVariants: QueryVariants(queries=["trust in Allah"]),
        RetrievalGrade: RetrievalGrade(relevant_ids=["quran:2:153"], sufficient=True, reasoning="ok"),
        FinalAnswer: FinalAnswer(explanation="Patience is encouraged.", used_evidence_ids=["quran:2:153", "quran:9:9"], confidence=.8),
        SafetyCheck: SafetyCheck(has_unsupported_claims=False),
        RewriteResult: RewriteResult(standalone_question="What does Quran 2:153 mean?", referenced_ids=["quran:2:153"]),
        DocumentProposal: DocumentProposal(title="T", summary="S", doc_type="tafsir", topics=["x"]),
    }
    monkeypatch.setattr(llm, "structured", lambda schema: RunnableLambda(lambda _: out[schema]))
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([EV]) for c in ("quran", "hadith", "reference_docs")})
    return out


def ask(g, q, tid="t1"):
    return g.invoke({"question": q, "messages": [HumanMessage(q)]}, {"configurable": {"thread_id": tid}})


def test_happy_path_and_followup_memory(stubs):
    g = graph.build_chat_graph(MemorySaver())
    r = ask(g, "I feel anxious")
    assert "Quran 2:153" in r["final_text"] and "quran:9:9" not in r["final_text"]
    assert r["last_refs"][0]["id"] == "quran:2:153"
    r2 = ask(g, "What does the first verse mean?")
    assert r2["standalone_question"] == "What does Quran 2:153 mean?"
    assert len(r2["messages"]) == 4


def test_crisis_short_circuits(stubs):
    r = ask(graph.build_chat_graph(MemorySaver()), "I want to die")
    assert "emergency" in r["final_text"] and not r.get("evidence")


def test_no_evidence_refuses(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([]) for c in ("quran", "hadith", "reference_docs")})
    r = ask(graph.build_chat_graph(MemorySaver()), "obscure")
    assert "won't guess" in r["final_text"]


def test_unsupported_claim_withholds_explanation(stubs):
    stubs[SafetyCheck] = SafetyCheck(has_unsupported_claims=True, issues=["x"])
    r = ask(graph.build_chat_graph(MemorySaver()), "q")
    assert "could not produce an explanation" in r["final_text"]


def test_ruling_adds_scholar_note(stubs):
    r = ask(graph.build_chat_graph(MemorySaver()), "Is this halal?")
    assert "qualified scholar" in r["final_text"]


def test_admin_interrupt_and_resume(stubs, tmp_path, monkeypatch):
    published = []
    import deenguide.vectorstore as vs
    class Store:
        def add_documents(self, docs, ids): published.extend(docs)
    monkeypatch.setattr(vs, "get_store", lambda name: Store())
    f = tmp_path / "tafsir.txt"; f.write_text("Some tafsir text. " * 40)
    g = admin_graph.build_admin_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "a1"}}
    g.invoke({"file_path": str(f)}, cfg)
    snap = g.get_state(cfg)
    assert snap.next == ("review",) and not published          # paused, nothing indexed
    assert snap.tasks[0].interrupts[0].value["proposal"]["title"] == "T"
    out = g.invoke(Command(resume={"approved": True, "reviewer": "Ali"}), cfg)
    assert out["status"].startswith("published") and published and published[0].metadata["reviewer"] == "Ali"


def test_admin_reject_indexes_nothing(stubs, tmp_path, monkeypatch):
    import deenguide.vectorstore as vs
    monkeypatch.setattr(vs, "get_store", lambda n: (_ for _ in ()).throw(AssertionError("must not index")))
    f = tmp_path / "d.txt"; f.write_text("text " * 100)
    g = admin_graph.build_admin_graph(MemorySaver()); cfg = {"configurable": {"thread_id": "a2"}}
    g.invoke({"file_path": str(f)}, cfg)
    assert g.invoke(Command(resume={"approved": False, "reviewer": "Ali"}), cfg)["status"] == "rejected"


def test_invalid_file_rejected(tmp_path):
    g = admin_graph.build_admin_graph(MemorySaver())
    out = g.invoke({"file_path": str(tmp_path / "x.exe")}, {"configurable": {"thread_id": "a3"}})
    assert out["status"] == "invalid"
