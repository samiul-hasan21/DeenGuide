from datetime import date, timedelta
import pytest
from deenguide import content, daily


def test_same_day_same_result_and_references_exist():
    d = date(2026, 11, 26)
    assert daily.daily_ayah(d) == daily.daily_ayah(d) and daily.daily_hadith(d) == daily.daily_hadith(d)
    a, h = daily.daily_ayah(d), daily.daily_hadith(d)
    assert content.resolve_ref(a["ref"]) and a["arabic"] and a["translation"]
    assert content.resolve_ref(h["id"]) and h["text"]


def test_any_full_window_shows_every_item_exactly_once():
    for items, fn, key in ((content.curated_quran(), daily.daily_ayah, "ref"), (daily.eligible_hadith(), daily.daily_hadith, "id")):
        n = len(items)
        for start in (date(2026, 1, 1), date(2026, 7, 19), date(2031, 2, 3)):
            window = [fn(start + timedelta(days=i))[key] for i in range(n)]
            assert len(set(window)) == n, (key, start)


def test_long_story_hadith_are_never_the_hadith_of_the_day():
    short = {h["id"] for h in daily.eligible_hadith()}
    assert all(len(h["text"]) <= daily.MAX_DAILY_HADITH_CHARS for h in daily.eligible_hadith())
    assert len(short) < len(content.curated_hadith()) and "hadith:sahih-muslim:3005" not in short
    for i in range(500):
        assert daily.daily_hadith(date(2026, 1, 1) + timedelta(days=i))["id"] in short


def test_never_the_same_item_two_days_in_a_row():
    prev = None
    for i in range(3000):
        d = date(2026, 1, 1) + timedelta(days=i)
        cur = (daily.daily_ayah(d)["ref"], daily.daily_hadith(d)["id"])
        assert prev is None or (cur[0] != prev[0] and cur[1] != prev[1]), i
        prev = cur


def test_pattern_repeats_only_after_a_full_cycle():
    n = len(content.curated_quran())
    d = date(2026, 3, 3)
    assert daily.daily_ayah(d)["ref"] == daily.daily_ayah(d + timedelta(days=n))["ref"]
    assert daily.daily_ayah(d)["ref"] != daily.daily_ayah(d + timedelta(days=n - 1))["ref"]


def test_ayah_and_hadith_vary_independently():
    days = [date(2026, 5, 1) + timedelta(days=i) for i in range(30)]
    pairs = {(daily.daily_ayah(d)["ref"], daily.daily_hadith(d)["id"]) for d in days}
    assert len(pairs) == 30


@pytest.mark.parametrize("text,expected", [("2026-11-26", date(2026, 11, 26)), ("2026-11-26T10:00", date(2026, 11, 26)), (" 2024-02-29 ", date(2024, 2, 29))])
def test_parse_day(text, expected):
    assert daily.parse_day(text) == expected


@pytest.mark.parametrize("bad", ["", None, "garbage", "2026-13-40", "26/11/2026", 5])
def test_parse_day_falls_back(bad):
    fallback = date(2000, 1, 1)
    assert daily.parse_day(bad, fallback) == fallback
    assert isinstance(daily.parse_day(bad), date)


def test_prompt_and_labels():
    d = date(2026, 11, 26)
    assert daily.reflection_prompt(d) in daily.PROMPTS and daily.reflection_prompt(d) == daily.reflection_prompt(d)
    assert daily.day_label(d, today=d) == "Today · Thursday, 26 November 2026"
    assert daily.day_label(d - timedelta(days=1), today=d).startswith("Yesterday · ")
    assert daily.day_label(d - timedelta(days=5), today=d) == "Saturday, 21 November 2026"
