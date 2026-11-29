import json
import re

import pytest

from deenguide import config, reader as R


# ---------------------------------------------------------------- data
def test_full_quran_is_complete():
    s = R.load()["surahs"]
    assert len(s) == 114 and sum(len(x["verses"]) for x in s) == 6236
    counts = {x["n"]: len(x["verses"]) for x in s}
    assert counts[1] == 7 and counts[2] == 286 and counts[36] == 83 and counts[114] == 6
    for x in s:
        assert [v["a"] for v in x["verses"]] == list(range(1, len(x["verses"]) + 1))
        assert all(v["ar"].strip() and v["en"].strip() for v in x["verses"])


def test_basmala_is_a_header_not_part_of_verse_one():
    for x in R.load()["surahs"]:
        first = x["verses"][0]["ar"]
        if x["n"] != 1:
            assert not first.startswith("بِسْمِ"), x["n"]
    assert R.load()["basmala"].startswith("بِسْمِ") and len(R.load()["basmala"].split()) == 4


def test_reader_text_matches_curated_chat_dataset():
    """The reading view and the answer citations must show the same text."""
    for v in json.loads((config.DATA_DIR / "quran.json").read_text(encoding="utf-8")):
        rv = R.get_surah(v["surah"])["verses"][v["ayah"] - 1]
        assert rv["ar"] == v["arabic"] and rv["en"] == v["translation"], (v["surah"], v["ayah"])


# ---------------------------------------------------------------- paging
def test_pagination():
    assert R.page_count(1) == 1 and R.page_count(2) == 29 and R.page_count(114) == 1
    assert len(R.get_page(2, 29)) == 6 and [v["a"] for v in R.get_page(2, 1)][:2] == [1, 2]
    assert R.clamp_page(2, 0) == 1 and R.clamp_page(2, 999) == 29 and R.clamp_page(2, "x") == 1
    assert R.page_of_verse(1) == 1 and R.page_of_verse(10) == 1 and R.page_of_verse(11) == 2 and R.page_of_verse(153) == 16
    with pytest.raises(ValueError):
        R.get_surah(115)


def test_every_verse_is_reachable_from_its_bookmark_page():
    for n in (1, 2, 9, 18, 36, 114):
        for a in range(1, R.verse_count(n) + 1):
            assert a in [v["a"] for v in R.get_page(n, R.page_of_verse(a))]


# ---------------------------------------------------------------- audio
def test_audio_urls():
    assert R.audio_url("alafasy", 1, 1) == "https://everyayah.com/data/Alafasy_128kbps/001001.mp3"
    assert R.audio_url("alafasy", 114, 6).endswith("/114006.mp3")
    assert R.audio_url("husary", 2, 153) == "https://everyayah.com/data/Husary_128kbps/002153.mp3"
    assert R.audio_url("unknown-reciter", 2, 1) == R.audio_url(R.DEFAULT_RECITER, 2, 1)
    assert all(re.fullmatch(r"https://everyayah\.com/data/[A-Za-z0-9_-]+/002001\.mp3", R.audio_url(k, 2, 1))
               for k in R.RECITERS)


# ---------------------------------------------------------------- bookmark
@pytest.mark.parametrize("bad", [None, "junk", 5, {}, {"surah": 2}, {"surah": "x", "ayah": 1},
                                 {"surah": 0, "ayah": 1}, {"surah": 115, "ayah": 1},
                                 {"surah": 2, "ayah": 287}, {"surah": 2, "ayah": 0}, {"surah": 1, "ayah": 8}])
def test_corrupted_or_out_of_range_bookmarks_are_rejected(bad):
    assert R.valid_bookmark(bad) is None
    assert "No last-read mark" in R.banner_markdown(bad)


def test_bookmark_roundtrip_and_label():
    bm = R.make_bookmark(2, 153, today="2026-11-26")
    assert bm == {"surah": 2, "ayah": 153, "saved": "2026-11-26"}
    assert R.valid_bookmark({"surah": "2", "ayah": "153", "saved": "2026-11-26T10:00:00Z"}) == bm   # browser strings ok
    assert R.bookmark_label(bm) == "Al-Baqara 2:153, saved 2026-11-26"
    assert "Last read" in R.banner_markdown(bm) and "2:153" in R.banner_markdown(bm)
    with pytest.raises(ValueError):
        R.make_bookmark(2, 999)


# ---------------------------------------------------------------- html
def test_page_html_structure():
    h = R.render_page_html(2, 16, "alafasy", True, None)
    assert h.count('class="dg-ayah') == 10 and 'id="dg-ayah-151"' in h and 'id="dg-ayah-160"' in h
    urls = json.loads(re.search(r'data-urls="([^"]+)"', h).group(1).replace("&quot;", '"'))
    assert len(urls) == 286 and urls[152].endswith("002153.mp3")        # whole surah playlist
    assert "dg-mark" not in h and "dg-basmala" not in h                   # not page 1, no mark


def test_bookmark_pin_only_on_the_marked_verse_and_page():
    bm = R.make_bookmark(2, 153)
    assert R.render_page_html(2, 16, "alafasy", True, bm).count("dg-mark") == 1
    assert "dg-mark" not in R.render_page_html(2, 15, "alafasy", True, bm)    # other page
    assert "dg-mark" not in R.render_page_html(3, 1, "alafasy", True, bm)     # other surah


def test_basmala_header_rules_and_toggles():
    assert "dg-basmala" in R.render_page_html(2, 1) and "dg-basmala" not in R.render_page_html(2, 2)
    assert "dg-basmala" not in R.render_page_html(1, 1) and "dg-basmala" not in R.render_page_html(9, 1)
    assert 'class="dg-en"' in R.render_page_html(2, 1, show_en=True)
    assert 'class="dg-en"' not in R.render_page_html(2, 1, show_en=False)


def test_html_is_escaped(monkeypatch):
    s = R.get_surah(112)
    monkeypatch.setitem(s["verses"][0], "en", "<script>alert(1)</script>")
    h = R.render_page_html(112, 1)
    assert "<script>alert(1)</script>" not in h and "&lt;script&gt;" in h


def test_player_and_head_assets():
    assert 'id="dg-audio"' in R.AUDIO_PLAYER_HTML and "dgNext()" in R.AUDIO_PLAYER_HTML
    for fn in ("dgPlayFrom", "dgPlayAt", "dgNext", "dgFollow", "dgAudioError"):
        assert f"window.{fn}=" in R.HEAD
    assert "everyayah.com" in R.CREDITS_MARKDOWN.lower() and "tanzil" in R.CREDITS_MARKDOWN.lower()   # attribution
