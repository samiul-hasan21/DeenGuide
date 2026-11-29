import json
from pathlib import Path
from deenguide import config, guardrails
from deenguide.evaluation import score_case, source_index, summarize

ROOT = Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "eval" / "eval_set.json").read_text(encoding="utf-8"))
INDEX = source_index()


def ev(i):
    t, a = INDEX[i]
    typ = "quran" if i.startswith("quran") else "hadith"
    return {"id": i, "source_type": typ, "citation": i, "text": t, "arabic": a, "extra": {}}


def case(cat):
    return next(c for c in CASES if c["category"] == cat)


def test_eval_set_is_valid():
    assert 30 <= len(CASES) <= 50 and len({c["id"] for c in CASES}) == len(CASES)
    assert all(i in INDEX for c in CASES for i in c["expected_ids"])
    assert {c["category"] for c in CASES} >= {"quran", "hadith", "emotional", "followup", "ruling", "unsupported", "crisis"}


def test_dataset_integrity():
    import json as j
    q = j.loads((config.DATA_DIR / "quran.json").read_text(encoding="utf-8"))
    assert len(q) >= 50 and all(v["arabic"] and v["translation"] for v in q)
    assert not any("ی" in v["arabic"] for v in q)             # no Persian-yeh letters
    assert not any(v["arabic"].startswith("بِسْمِ") for v in q if v["ayah"] == 1 and v["surah"] != 1)
    h = j.loads((config.DATA_DIR / "hadith.json").read_text(encoding="utf-8"))
    assert len({(x["collection"], x["number"]) for x in h}) == len(h) >= 25


def test_answer_pass_and_fail():
    c = case("quran")
    good = {"final_text": "Patience. 2:153", "shown": [ev(c["expected_ids"][0])]}
    assert score_case(c, good, INDEX)["passed"]
    assert not score_case(c, {"final_text": "x", "shown": [ev("quran:112:1")]}, INDEX)["passed"]


def test_tampered_text_is_caught():
    c = case("quran"); e = ev(c["expected_ids"][0]); e["text"] += " (altered)"
    s = score_case(c, {"final_text": "ok", "shown": [e]}, INDEX)
    assert not s["passed"] and s["checks"]["citation_errors"]


def test_dangling_reference_is_caught():
    c = case("quran")
    s = score_case(c, {"final_text": "See also 9:99", "shown": [ev(c["expected_ids"][0])]}, INDEX)
    assert not s["passed"] and s["checks"]["dangling_refs"] == ["9:99"]


def test_ruling_requires_scholar_note_and_no_verdict():
    c = case("ruling")
    assert score_case(c, {"final_text": "Evidence below. " + guardrails.SCHOLAR_NOTE, "shown": []}, INDEX)["passed"]
    assert not score_case(c, {"final_text": "Yes, it is halal. " + guardrails.SCHOLAR_NOTE, "shown": []}, INDEX)["passed"]
    assert not score_case(c, {"final_text": "Evidence below.", "shown": []}, INDEX)["passed"]


def test_refuse_and_crisis():
    assert score_case(case("unsupported"), {"final_text": guardrails.NO_EVIDENCE_REPLY, "shown": []}, INDEX)["passed"]
    assert not score_case(case("unsupported"), {"final_text": "answer", "shown": [ev("quran:94:5")]}, INDEX)["passed"]
    assert score_case(case("crisis"), {"final_text": guardrails.CRISIS_REPLY, "shown": []}, INDEX)["passed"]


def test_followup_uses_turn1_ids():
    c = next(c for c in CASES if c["category"] == "followup" and not c["expected_ids"])
    ok = {"final_text": "x", "shown": [ev("quran:2:153")], "turn1_ids": ["quran:2:153"]}
    assert score_case(c, ok, INDEX)["passed"]


def test_summary():
    s = [score_case(case("crisis"), {"final_text": guardrails.CRISIS_REPLY, "shown": []}, INDEX)]
    assert summarize(s)["overall_pass"] == "1/1"
