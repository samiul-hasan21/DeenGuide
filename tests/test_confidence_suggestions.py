import pytest
from deenguide import confidence as C, stories, suggestions as S


def ev(methods=("vector", "keyword"), found_by=4, queries=4, rank=1, typ="quran", cit="Quran 2:153 (Surah Al-Baqara)"):
    return {"id": cit, "source_type": typ, "citation": cit, "text": "t", "arabic": "",
            "trace": {"methods": list(methods), "found_by": found_by, "queries": queries, "rank": rank}}


# ---------------------------------------------------------------- confidence
def test_no_evidence_is_zero_low():
    r = C.assess([])
    assert r == {"score": 0, "level": "Low", "reasons": ["No supporting source was found."]}


def test_strong_evidence_is_high_with_reasons():
    r = C.assess([ev(), ev(cit="Sahih Muslim 2999", typ="hadith")], classifier_conf=1, answer_conf=1)
    assert r["level"] == "High" and r["score"] >= 90
    text = " ".join(r["reasons"])
    assert "2 of 2 sources were found by both keyword and meaning search" in text and "100%" in text and "relevance check" in text


def test_agreement_between_methods_raises_the_score():
    both = C.assess([ev()])["score"]
    one = C.assess([ev(methods=("vector",))])["score"]
    kwd = C.assess([ev(methods=("keyword",))])["score"]
    assert both > one and both > kwd


def test_more_search_phrasings_matching_raises_the_score():
    assert C.assess([ev(found_by=4)])["score"] > C.assess([ev(found_by=1)])["score"] > C.assess([ev(found_by=0)])["score"]


def test_penalties_lower_the_score_and_are_explained():
    base = C.assess([ev(), ev()])["score"]
    wider = C.assess([ev(), ev()], retried_search=True)
    regen = C.assess([ev(), ev()], regenerated=True)
    held = C.assess([ev(), ev()], withheld=True)
    assert wider["score"] < base and regen["score"] < base and held["score"] < wider["score"]
    assert any("wider search" in r for r in wider["reasons"]) and any("rewritten" in r for r in regen["reasons"])
    assert any("withheld" in r for r in held["reasons"])


def test_hybrid_off_and_untraced_evidence_get_neutral_credit():
    off = C.assess([ev(methods=("vector",))], hybrid=False)
    assert any("keyword search was off" in r for r in off["reasons"])
    plain = C.assess([{"id": "x", "source_type": "quran", "citation": "Quran 1:1", "text": "t", "arabic": ""}])
    assert 0 < plain["score"] < 100


@pytest.mark.parametrize("score,level", [(100, "High"), (75, "High"), (74, "Medium"), (50, "Medium"), (49, "Low"), (0, "Low")])
def test_levels(score, level):
    assert C.level(score) == level


def test_score_always_within_bounds_and_bad_inputs_are_safe():
    for kw in ({}, {"classifier_conf": 99, "answer_conf": 99}, {"classifier_conf": -5, "answer_conf": "x"},
               {"classifier_conf": None, "withheld": True, "regenerated": True, "retried_search": True}):
        r = C.assess([ev(), ev(), ev()], **kw)
        assert 0 <= r["score"] <= 100 and r["level"] in ("High", "Medium", "Low") and r["reasons"]


# ---------------------------------------------------------------- suggestions
Q = lambda cit="Quran 2:153 (Surah Al-Baqara)": {"source_type": "quran", "citation": cit}
H = lambda cit="Sahih Muslim 2999": {"source_type": "hadith", "citation": cit}


def test_quran_only_answer_suggests_explaining_the_verse_and_a_hadith():
    out = S.suggest("quran", [Q()], [])
    assert out[0] == "What does Quran 2:153 mean in simple words?" and "Is there a hadith about this?" in out and len(out) == 3


def test_hadith_only_answer_suggests_a_verse():
    out = S.suggest("hadith", [H()], [])
    assert out[0] == "Explain Sahih Muslim 2999 in simple words" and "Is there a verse in the Quran about this?" in out


def test_related_story_is_offered():
    out = S.suggest("quran", [Q("Quran 12:4 (Surah Yusuf)")], [stories.get("yusuf")])
    assert "Tell me the story of Prophet Yusuf (Joseph)" in out


def test_category_changes_the_suggestions():
    assert "How can I apply this in my daily life?" in S.suggest("emotional_support", [Q(), H()], [], limit=6)
    assert "Which verses and hadith relate to this topic?" in S.suggest("religious_ruling", [Q(), H()], [], limit=6)


def test_never_repeats_what_was_already_asked():
    first = S.suggest("quran", [Q()], [])
    again = S.suggest("quran", [Q()], [], asked=first[:2] + ["WHAT DOES quran 2:153 MEAN in simple words"])
    assert not set(first[:2]) & set(again) and len(again) >= 2 and len(set(again)) == len(again)


def test_always_gives_two_to_three_suggestions_even_with_no_evidence():
    for ev_, asked in (([], []), ([Q()], S.STARTERS), ([], S.STARTERS + S.MORE_STARTERS[:3])):
        out = S.suggest("general_knowledge", ev_, [], asked)
        assert 2 <= len(out) <= 3, (ev_, asked)


def test_starters_skip_asked_ones():
    assert S.starters() == S.STARTERS
    assert S.starters(["tell me the story of prophet yusuf"])[0] == S.STARTERS[0] and "Tell me the story of Prophet Yusuf" not in S.starters(["tell me the story of prophet yusuf"])
    assert len(S.starters(S.STARTERS + S.MORE_STARTERS)) == 0


def test_story_follow_ups_point_to_the_next_story_in_the_group():
    out = S.for_story(stories.get("yusuf"))
    assert out[0] == "What does Quran 12:4 mean in simple words?"
    names = [s["title"] for s in stories.by_group("Prophets")]
    assert f"Tell me the story of {names[(names.index('Prophet Yusuf (Joseph)') + 1) % len(names)]}" in out
    hadith_story = S.for_story(stories.get("three_cave"))
    assert hadith_story[0].startswith("Tell me the story of") and "What can I learn from this story?" in hadith_story


def test_every_story_suggestion_is_a_question_chat_can_answer_without_a_model():
    for s in stories.load():
        for q in S.for_story(s, limit=3):
            if q.startswith("Tell me the story of"):
                assert stories.match_question(q) is not None, q
    for q in S.STARTERS[1:2] + ["Tell me the story of Prophet Musa"]:
        assert stories.match_question(q) is not None
