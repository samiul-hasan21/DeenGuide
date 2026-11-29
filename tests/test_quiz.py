import json
from collections import Counter
import pytest
from deenguide import config, content, quiz, reader


@pytest.mark.parametrize("category", list(quiz.CATEGORIES))
@pytest.mark.parametrize("n", quiz.LENGTHS)
def test_requested_number_of_valid_unique_questions(category, n):
    for seed in range(40):
        qs = quiz.build_quiz(category, n, seed)
        assert len(qs) == n
        assert all(quiz.validate_question(q) == [] for q in qs)
        assert len({(q["prompt"], q["body"], q["choices"][q["answer"]]) for q in qs}) == n


def test_same_seed_same_quiz_different_seed_different():
    assert quiz.build_quiz("mixed", 10, 7) == quiz.build_quiz("mixed", 10, 7)
    assert quiz.build_quiz("mixed", 10, 7) != quiz.build_quiz("mixed", 10, 8)


def test_categories_are_respected_and_mixed_has_variety():
    assert {q["category"] for q in quiz.build_quiz("quran", 15, 1)} == {"quran"}
    assert {q["category"] for q in quiz.build_quiz("hadith", 15, 1)} == {"hadith"}
    assert {q["category"] for q in quiz.build_quiz("basics", 15, 1)} == {"basics"}
    assert {q["category"] for q in quiz.build_quiz("mixed", 15, 1)} == {"quran", "hadith", "basics"}
    assert len(quiz.build_quiz("nonsense", 5, 1)) == 5                      # unknown category falls back to mixed


def test_correct_answer_is_always_exactly_one_choice_and_position_varies():
    positions = Counter()
    for seed in range(200):
        for q in quiz.build_quiz("mixed", 10, seed):
            assert q["choices"].count(q["choices"][q["answer"]]) == 1
            positions[q["answer"]] += 1
    assert set(positions) == {0, 1, 2, 3} and min(positions.values()) > 0.15 * sum(positions.values())


# ---- facts are right, because they come from the verified data
def test_surah_of_verse_answer_matches_the_data():
    seen = 0
    for seed in range(300):
        for q in quiz.build_quiz("quran", 15, seed):
            if q["kind"] == "surah_of_verse":
                v = next(x for x in content.curated_quran() if x["arabic"] == q["arabic"])
                assert q["choices"][q["answer"]] == v["surah_name"] and f"{v['surah']}:{v['ayah']}" in q["explanation"]
                seen += 1
    assert seen > 100


def test_verse_count_and_number_and_meaning_match_the_data():
    surahs = {s["name"]: s for s in reader.load()["surahs"]}
    kinds = Counter()
    for seed in range(300):
        for q in quiz.build_quiz("quran", 15, seed):
            right = q["choices"][q["answer"]]
            if q["kind"] == "verse_count":
                name = q["prompt"].split("Surah ")[1].split(" have")[0]
                assert int(right) == len(surahs[name]["verses"])
            elif q["kind"] == "surah_meaning":
                name = q["prompt"].split("Surah ")[1].split(" mean")[0]
                assert right == surahs[name]["meaning"]
            elif q["kind"] == "surah_number":
                if q["prompt"].startswith("Which surah is number"):
                    n = int(q["prompt"].split("number ")[1].split(" in")[0])
                    assert right == reader.get_surah(n)["name"]
                else:
                    name = q["prompt"].split("Surah ")[1].split(" in the")[0]
                    assert int(right) == surahs[name]["n"]
            kinds[q["kind"]] += 1
    assert set(kinds) >= {"verse_count", "surah_meaning", "surah_number"}


def test_hadith_questions_match_the_data():
    hadith = content.curated_hadith()
    kinds = Counter()
    for seed in range(300):
        for q in quiz.build_quiz("hadith", 15, seed):
            right = q["choices"][q["answer"]]
            kinds[q["kind"]] += 1
            if q["kind"] == "source":
                cands = [h for h in hadith if q["body"].rstrip("…")[:60] in h["text"]]
                assert cands and right in {h["collection"] for h in cands}
            elif q["kind"] == "narrator":
                assert any(n["narrator"] == right and q["body"].rstrip("…")[:60] in n["body"] for n in quiz._narrations())
            elif q["kind"] == "book":
                assert any(h["book"] == right and q["body"].rstrip("…")[:60] in h["text"] for h in hadith if h["collection"] == "Sahih al-Bukhari")
    assert set(kinds) == {"source", "narrator", "book"}


def test_narrator_question_never_leaks_the_answer_and_names_are_clean():
    for n in quiz._narrations():
        assert "`" not in n["narrator"] and "Narrated" not in n["body"] and n["narrator"] not in n["body"][:40]
    assert len({n["narrator"] for n in quiz._narrations()}) >= 4


def test_bodies_are_short_enough_to_read():
    for seed in range(100):
        for q in quiz.build_quiz("mixed", 15, seed):
            assert len(q["body"]) <= 330


# ---- curated files
def test_curated_basics_are_well_formed():
    for b in json.loads((config.DATA_DIR / "quiz" / "basics.json").read_text(encoding="utf-8")):
        assert b["correct"] not in b["wrong"] and len(set(b["wrong"])) == len(b["wrong"]) >= 3 and b["explain"].strip()
    terms = json.loads((config.DATA_DIR / "quiz" / "vocabulary.json").read_text(encoding="utf-8"))
    assert len({t["term"] for t in terms}) == len(terms) and len({t["meaning"] for t in terms}) == len(terms)


# ---- answering
def test_check_and_messages():
    q = quiz.build_quiz("basics", 1, 3)[0]
    ok, msg = quiz.check(q, q["answer"])
    assert ok and msg.startswith("✅") and q["explanation"] in msg
    wrong = (q["answer"] + 1) % 4
    ok, msg = quiz.check(q, wrong)
    assert not ok and q["choices"][q["answer"]] in msg and msg.startswith("❌")
    assert quiz.check(q, None)[0] is False
    assert "excellent" in quiz.result_message(10, 10) and "Very good" in quiz.result_message(7, 10)
    assert "Good effort" in quiz.result_message(5, 10) and "learner" in quiz.result_message(1, 10)
    assert "0/0" in quiz.result_message(0, 0)
