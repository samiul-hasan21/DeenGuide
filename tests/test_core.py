from langchain_core.documents import Document
from deenguide import guardrails
from deenguide.retrieval import reciprocal_rank_fusion


def doc(i):
    return Document(page_content=i, metadata={"id": i})


def test_rrf_promotes_items_found_by_multiple_queries():
    fused = reciprocal_rank_fusion([[doc("a"), doc("b"), doc("c")], [doc("c"), doc("b")], [doc("b")]])
    assert [d.metadata["id"] for d in fused][0] == "b"
    assert {d.metadata["id"] for d in fused} == {"a", "b", "c"}


def test_rrf_works_on_evidence_dicts():
    assert reciprocal_rank_fusion([[{"id": "x"}], [{"id": "x"}, {"id": "y"}]])[0]["id"] == "x"


def test_rule_flags():
    assert guardrails.rule_flags("Is music haram?")["ruling"]
    assert guardrails.rule_flags("I want to die")["crisis"]
    assert not any(guardrails.rule_flags("What is patience?").values())


EV = [{"id": "quran:2:153", "source_type": "quran", "citation": "Quran 2:153", "text": "t", "arabic": "", "extra": {}}]


def test_unsupported_ref_detected():
    assert guardrails.find_unsupported_refs("See 2:153 and 9:99", EV) == ["9:99"]


def test_hydrate_drops_invented_ids():
    assert [e["id"] for e in guardrails.hydrate_citations(["quran:2:153", "quran:99:1"], EV)] == ["quran:2:153"]
