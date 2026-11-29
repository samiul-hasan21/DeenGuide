import pytest
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import EV, FakeTool, stubs  # noqa: F401  (stubs is a fixture)
from deenguide import graph
from deenguide.chat_service import export_markdown, load_history, reveal_steps, stream_chat
from deenguide.conversations import DEFAULT_TITLE, ConversationStore
from deenguide.filters import describe, is_restricted, normalize_filters
from deenguide.retrieval import build_where

HADITH_EV = {**EV, "id": "hadith:sahih-muslim:2999", "source_type": "hadith", "citation": "Sahih Muslim, Hadith 2999"}


class Recorder(FakeTool):
    def __init__(self, ev):
        super().__init__(ev); self.calls = []
    def invoke(self, args):
        self.calls.append(args); return list(self.ev)


def tools(monkeypatch):
    t = {"quran": Recorder([EV]), "hadith": Recorder([HADITH_EV]), "reference_docs": Recorder([])}
    monkeypatch.setattr(graph, "TOOLS", t)
    return t


def run(g, q, filters=None, tid="t"):
    return list(stream_chat(g, tid, q, filters))


# ---------------------------------------------------------------- filters
def test_filter_defaults_and_empty():
    d = normalize_filters(None)
    assert d["sources"] == ["quran", "hadith", "reference_docs"] and not is_restricted(d)
    assert normalize_filters({"sources": []})["sources"] == []          # empty stays empty
    assert normalize_filters({"sources": ["bogus", "quran"]})["sources"] == ["quran"]


def test_hadith_without_a_book_is_dropped_and_described():
    f = normalize_filters({"sources": ["quran", "hadith"], "hadith_collections": []})
    assert f["sources"] == ["quran"]
    g = normalize_filters({"sources": ["hadith"], "hadith_collections": ["Sahih Muslim"]})
    assert is_restricted(g) and describe(g) == "Hadith (Sahih Muslim)"


def test_build_where():
    assert build_where() == {"approved": True}
    assert build_where({"collection": {"$in": ["Sahih Muslim"]}}) == {
        "$and": [{"approved": True}, {"collection": {"$in": ["Sahih Muslim"]}}]}


def test_quran_only_filter_never_calls_hadith_tool(stubs, monkeypatch):
    t = tools(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    ev = run(g, "I feel anxious", {"sources": ["quran"]})
    assert t["quran"].calls and not t["hadith"].calls and not t["reference_docs"].calls
    assert "Quran 2:153" in ev[-1]["text"]


def test_hadith_book_filter_is_passed_to_tool(stubs, monkeypatch):
    t = tools(monkeypatch)
    run(graph.build_chat_graph(MemorySaver()), "I feel anxious",
        {"hadith_collections": ["Sahih Muslim"]})
    assert all(c["collections"] == ["Sahih Muslim"] for c in t["hadith"].calls)
    assert all("collections" not in c for c in t["quran"].calls)


def test_no_matching_source_refuses_with_filter_hint(stubs, monkeypatch):
    tools(monkeypatch)
    from deenguide.schemas import QuestionAnalysis
    stubs[QuestionAnalysis] = QuestionAnalysis(category="hadith", search_query="x",
                                               requires_human_review=False, confidence=.9)
    ev = run(graph.build_chat_graph(MemorySaver()), "a hadith question", {"sources": ["quran"]})
    assert "won't guess" in ev[-1]["text"] and "only Quran" in ev[-1]["text"]


# ---------------------------------------------------------------- streaming
def test_stream_emits_ordered_status_then_final(stubs, monkeypatch):
    tools(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    ev = run(g, "I feel anxious")
    nodes = [e["node"] for e in ev if e["type"] == "status"]
    assert nodes == ["rewrite", "classify", "retrieve", "grade", "generate", "validate"]
    assert ev[-1]["type"] == "final" and "Quran 2:153" in ev[-1]["text"]


def test_stream_crisis_has_no_retrieval_status(stubs, monkeypatch):
    tools(monkeypatch)
    ev = run(graph.build_chat_graph(MemorySaver()), "I want to die")
    assert "retrieve" not in [e.get("node") for e in ev] and "emergency" in ev[-1]["text"]


def test_reveal_steps():
    text = "one two three four five six seven eight nine ten eleven twelve thirteen\n\nnew paragraph"
    steps = reveal_steps(text, 4)
    assert steps[-1] == text and len(steps) > 2
    assert all(text.startswith(s) for s in steps) and [len(s) for s in steps] == sorted(len(s) for s in steps)
    assert reveal_steps("", 4) == [""]


# ---------------------------------------------------------------- saved chats
def test_conversation_store_lifecycle(tmp_path):
    s = ConversationStore(tmp_path / "c.sqlite")
    s.ensure("a"); s.ensure("a"); s.ensure("b")
    assert [c["thread_id"] for c in s.list_chats()] == ["b", "a"] and s.title("a") == DEFAULT_TITLE
    s.set_title_if_default("a", "  What does the Quran say   about patience?  ")
    assert s.title("a") == "What does the Quran say about patience?"
    s.set_title_if_default("a", "second question")            # only the first question names the chat
    assert s.title("a").startswith("What does")
    s.rename("a", "My patience chat"); s.rename("a", "   ")      # blank rename ignored
    assert s.title("a") == "My patience chat"
    s.touch("a"); assert s.list_chats()[0]["thread_id"] == "a"
    assert s.choices()[0][1] == "a" and "My patience chat" in s.choices()[0][0]
    s.delete("a"); assert [c["thread_id"] for c in s.list_chats()] == ["b"] and s.title("a") == ""


def test_store_persists_across_instances(tmp_path):
    ConversationStore(tmp_path / "c.sqlite").ensure("x")
    assert ConversationStore(tmp_path / "c.sqlite").title("x") == DEFAULT_TITLE


def test_history_reload_and_export(stubs, monkeypatch, tmp_path):
    tools(monkeypatch)
    g = graph.build_chat_graph(MemorySaver())
    run(g, "I feel anxious", tid="chat1"); run(g, "What does the first verse mean?", tid="chat1")
    h = load_history(g, "chat1")
    assert [m["role"] for m in h] == ["user", "assistant", "user", "assistant"]
    assert load_history(g, "never-used") == []
    p = export_markdown(h, "My chat: patience/hope?", tmp_path)
    text = p.read_text(encoding="utf-8")
    assert p.name == "deenguide_My_chat_patience_hope.md" and "**You:**" in text and "Quran 2:153" in text
