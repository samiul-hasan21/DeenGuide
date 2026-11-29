import json
import pytest
from deenguide import content, userdata as U

T = "2026-11-26T10:00:00+00:00"


def fresh():
    return U.empty()


# ---------------------------------------------------------------- refs
@pytest.mark.parametrize("raw,canon", [
    ("2:153", "quran:2:153"), ("Quran 2:153", "quran:2:153"), ("quran:2:153", "quran:2:153"),
    (" 112 : 1 ", "quran:112:1"), ("2.153", "quran:2:153"), ("hadith:sahih-muslim:2999", "hadith:sahih-muslim:2999"),
    ("HADITH:Sahih-Muslim:2999", "hadith:sahih-muslim:2999"),
])
def test_parse_ref_ok(raw, canon):
    assert content.parse_ref(raw) == canon


@pytest.mark.parametrize("raw", ["", None, 5, "2:287", "2:0", "115:1", "0:1", "abc", "hadith:sahih-muslim:99999", "hadith:", "2:153:1"])
def test_parse_ref_rejects(raw):
    assert content.parse_ref(raw) is None


def test_resolve_ref_quran_and_hadith():
    q = content.resolve_ref("94:5")
    assert q["type"] == "quran" and "Ash-Sharh" in q["title"] and q["arabic"] and q["en"] and q["audio"].endswith("094005.mp3")
    h = content.resolve_ref("hadith:sahih-muslim:2999")
    assert h["type"] == "hadith" and h["title"] == "Sahih Muslim 2999" and h["url"].startswith("https://sunnah.com")
    assert content.resolve_ref("nope") is None


def test_every_curated_item_resolves():
    for v in content.curated_quran():
        assert content.resolve_ref(content.quran_ref(v["surah"], v["ayah"]))
    for h in content.curated_hadith():
        assert content.resolve_ref(h["id"])["en"] == h["text"]


# ---------------------------------------------------------------- journal
def test_add_entry_cleans_everything():
    d, e = U.add_entry(fresh(), "  Alhamdulillah.\nA good day.  ", "grateful", "Family, #Dua, family; ramadan 2026", "Quran 2:153", now=T)
    assert e["text"] == "Alhamdulillah.\nA good day." and e["mood"] == "grateful"
    assert e["tags"] == ["family", "dua", "ramadan-2026"] and e["ref"] == "quran:2:153" and e["created"] == T == e["updated"]
    assert d["journal"][0] == e and fresh()["journal"] == []            # original untouched


def test_unknown_mood_becomes_other_and_empty_text_rejected():
    assert U.add_entry(fresh(), "x", "bogus")[1]["mood"] == "other"
    for bad in ("", "   ", None):
        with pytest.raises(ValueError, match="write something"):
            U.add_entry(fresh(), bad)
    with pytest.raises(ValueError, match="too long"):
        U.add_entry(fresh(), "x" * (U.MAX_TEXT + 1))
    with pytest.raises(ValueError, match="not found"):
        U.add_entry(fresh(), "x", ref="2:999")


def test_tags_limits():
    assert U.parse_tags("") == [] and U.parse_tags(None) == []
    assert len(U.parse_tags(",".join(f"t{i}" for i in range(20)))) == U.MAX_TAGS
    assert U.parse_tags("x" * 100)[0] == "x" * U.MAX_TAG_LEN
    assert U.parse_tags("<b>hi</b>, a b") == ["bhib", "a-b"]
    assert U.parse_tags(["Sabr", "sabr", " "]) == ["sabr"]


def test_update_and_delete_entry():
    d, e = U.add_entry(fresh(), "first", "sad", "a", None, now=T)
    d2, e2 = U.update_entry(d, e["id"], "edited", "hopeful", "b", "94:5", now="2026-11-27T00:00:00+00:00")
    assert (e2["text"], e2["mood"], e2["tags"], e2["ref"], e2["created"], e2["updated"]) == (
        "edited", "hopeful", ["b"], "quran:94:5", T, "2026-11-27T00:00:00+00:00")
    assert d["journal"][0]["text"] == "first"                              # immutability
    with pytest.raises(ValueError):
        U.update_entry(d, "missing", "x")
    with pytest.raises(ValueError):
        U.update_entry(d, e["id"], "")
    assert U.delete_entry(d2, e["id"])["journal"] == []
    with pytest.raises(ValueError):
        U.delete_entry(d2, "missing")


def test_search_entries():
    d = fresh()
    for text, mood, tags in [("Patience in hardship", "struggling", "sabr"), ("Grateful for family", "grateful", "family,shukr"),
                             ("Quiet morning", "peaceful", "")]:
        d, _ = U.add_entry(d, text, mood, tags)
    assert [e["text"] for e in U.search_entries(d, "PATIENCE")] == ["Patience in hardship"]
    assert len(U.search_entries(d, "shukr")) == 1                          # matches tags too
    assert len(U.search_entries(d, mood="grateful")) == 1 and len(U.search_entries(d, mood="all")) == 3
    assert len(U.search_entries(d, tag="family")) == 1 and len(U.search_entries(d, "zzz")) == 0
    assert U.all_tags(d) == ["family", "sabr", "shukr"]


def test_journal_markdown():
    d, _ = U.add_entry(fresh(), "Line one\nLine two", "hopeful", "dua", "94:5", now=T)
    md = U.journal_markdown(d)
    assert md.startswith("# My DeenGuide Journal") and "## 2026-11-26 · 🌱 Hopeful" in md and "#dua" in md
    assert "Quran 94:5" in md and "Line one\nLine two" in md and U.journal_markdown(fresh()) == ""


# ---------------------------------------------------------------- collections and bookmarks
def test_default_collection_protected():
    d = fresh()
    assert [c["id"] for c in d["collections"]] == ["favorites"]
    with pytest.raises(ValueError):
        U.rename_collection(d, "favorites", "x")
    with pytest.raises(ValueError):
        U.delete_collection(d, "favorites")


def test_collection_names_unique_and_validated():
    d, c = U.add_collection(fresh(), "  Patience   verses ")
    assert c["name"] == "Patience verses"
    for dup in ("patience verses", "FAVORITES"):
        with pytest.raises(ValueError, match="already"):
            U.add_collection(d, dup)
    with pytest.raises(ValueError):
        U.add_collection(d, "   ")
    d2 = U.rename_collection(d, c["id"], "Hope")
    assert U.get_collection(d2, c["id"])["name"] == "Hope"
    d3, c3 = U.add_collection(d2, "Other")
    with pytest.raises(ValueError, match="already"):
        U.rename_collection(d3, c3["id"], "hope")
    d4 = U.rename_collection(d3, c["id"], "HOPE")                           # renaming to its own name is fine
    assert U.get_collection(d4, c["id"])["name"] == "HOPE"


def test_bookmark_add_dedupe_and_note():
    d, b, created = U.add_bookmark(fresh(), "2:153", note="remember", now=T)
    assert created and b["ref"] == "quran:2:153" and b["collection"] == "favorites" and b["note"] == "remember"
    d, b2, created2 = U.add_bookmark(d, "Quran 2:153", note="new note")
    assert not created2 and b2["id"] == b["id"] and len(d["bookmarks"]) == 1 and d["bookmarks"][0]["note"] == "new note"
    d, _, _ = U.add_bookmark(d, "2:153", note="")                            # blank note keeps the old one
    assert d["bookmarks"][0]["note"] == "new note"
    d, c = U.add_collection(d, "Hope")
    d, _, created3 = U.add_bookmark(d, "2:153", c["id"])                     # same verse, other collection: allowed
    assert created3 and len(d["bookmarks"]) == 2
    with pytest.raises(ValueError):
        U.add_bookmark(d, "2:999")
    with pytest.raises(ValueError):
        U.add_bookmark(d, "2:153", "nope")


def test_hadith_bookmark_and_listing():
    d, _, _ = U.add_bookmark(fresh(), "hadith:sahih-muslim:2999")
    d, c = U.add_collection(d, "Hope")
    d, _, _ = U.add_bookmark(d, "94:5", c["id"])
    assert len(U.bookmarks_in(d)) == 2 == len(U.bookmarks_in(d, "all"))
    assert [b["ref"] for b in U.bookmarks_in(d, c["id"])] == ["quran:94:5"]


def test_move_remove_note():
    d, b, _ = U.add_bookmark(fresh(), "2:153")
    d, c = U.add_collection(d, "Hope")
    assert U.move_bookmark(d, b["id"], c["id"])["bookmarks"][0]["collection"] == c["id"]
    assert U.set_bookmark_note(d, b["id"], "x" * 999)["bookmarks"][0]["note"] == "x" * U.MAX_NOTE
    assert U.remove_bookmark(d, b["id"])["bookmarks"] == []
    for fn, args in [(U.move_bookmark, ("zzz", c["id"])), (U.move_bookmark, (b["id"], "zzz")),
                     (U.remove_bookmark, ("zzz",)), (U.set_bookmark_note, ("zzz", "n"))]:
        with pytest.raises(ValueError):
            fn(d, *args)


def test_move_onto_existing_merges_instead_of_duplicating():
    d, c = U.add_collection(fresh(), "Hope")
    d, a, _ = U.add_bookmark(d, "2:153")
    d, b, _ = U.add_bookmark(d, "2:153", c["id"])
    d = U.move_bookmark(d, b["id"], "favorites")
    assert len(d["bookmarks"]) == 1


def test_delete_collection_keeps_bookmarks_in_favorites():
    d, c = U.add_collection(fresh(), "Hope")
    d, _, _ = U.add_bookmark(d, "2:153", c["id"])
    d, _, _ = U.add_bookmark(d, "94:5", c["id"])
    d, _, _ = U.add_bookmark(d, "94:5", "favorites")                         # duplicate of one inside the deleted collection
    out = U.delete_collection(d, c["id"])
    assert [x["id"] for x in out["collections"]] == ["favorites"]
    assert sorted(b["ref"] for b in out["bookmarks"]) == ["quran:2:153", "quran:94:5"]
    assert all(b["collection"] == "favorites" for b in out["bookmarks"])


# ---------------------------------------------------------------- quiz history
def test_quiz_history_and_stats():
    d = fresh()
    assert U.quiz_stats(d) == {"count": 0, "best_pct": 0, "last_pct": 0, "by_category": {}}
    d = U.record_quiz(d, "quran", 7, 10, now=T)
    d = U.record_quiz(d, "hadith", 5, 5, now=T)
    d = U.record_quiz(d, "quran", 3, 10, now=T)
    s = U.quiz_stats(d)
    assert s["count"] == 3 and s["best_pct"] == 100 and s["last_pct"] == 30 and s["by_category"] == {"quran": 70, "hadith": 100}
    for bad in ((11, 10), (-1, 10), (0, 0)):
        with pytest.raises(ValueError):
            U.record_quiz(d, "x", *bad)
    for _ in range(60):
        d = U.record_quiz(d, "mixed", 1, 2)
    assert len(d["quiz"]) == U.MAX_QUIZ


# ---------------------------------------------------------------- forgiving load / serialisation
def test_roundtrip():
    d, e = U.add_entry(fresh(), "x", "sad", "a", "2:153", now=T)
    d, b, _ = U.add_bookmark(d, "94:5", note="n")
    d, c = U.add_collection(d, "Hope")
    d = U.record_quiz(d, "mixed", 8, 10, now=T)
    assert U.loads(U.dumps(d)) == d


@pytest.mark.parametrize("raw", [None, "", "   ", "not json", "{broken", "[]", "null", "42", '"str"', b"\xff\xfe"])
def test_garbage_becomes_empty_store(raw):
    assert U.loads(raw) == U.empty()


def test_loads_repairs_damaged_content():
    raw = json.dumps({"v": 1, "journal": [
        {"id": "a", "text": "ok", "mood": "zzz", "tags": "Sabr, sabr", "ref": "999:1", "created": "2026-01-01", "updated": "2026-01-02"},
        {"id": "a", "text": "duplicate id"}, {"id": "b", "text": ""}, "junk", None, {"text": "no id"}],
        "collections": [{"id": "c1", "name": "Hope"}, {"id": "c2", "name": "hope"}, {"id": "favorites", "name": "X"}, {"name": "no id"}, 5],
        "bookmarks": [{"ref": "2:153", "collection": "ghost"}, {"ref": "2:153", "collection": "favorites"}, {"ref": "bad"},
                      {"ref": "94:5", "collection": "c1", "note": "n" * 999}],
        "quiz": [{"category": "q", "score": 3, "total": 5}, {"category": "q", "score": 9, "total": 5}, {"score": "x"}, 7]})
    d = U.loads(raw)
    assert [e["text"] for e in d["journal"]] == ["no id", "ok"] or [e["text"] for e in d["journal"]] == ["ok", "no id"]
    ok = next(e for e in d["journal"] if e["text"] == "ok")
    assert ok["mood"] == "other" and ok["tags"] == ["sabr"] and ok["ref"] is None
    assert [c["id"] for c in d["collections"]] == ["favorites", "c1"] and d["collections"][0]["name"] == "Favorites"
    assert len(d["bookmarks"]) == 2 and {b["collection"] for b in d["bookmarks"]} == {"favorites", "c1"}
    assert len(next(b for b in d["bookmarks"] if b["ref"] == "quran:94:5")["note"]) == U.MAX_NOTE
    assert d["quiz"] == [{"date": "", "category": "q", "score": 3, "total": 5}]


# ---------------------------------------------------------------- backup / restore
def test_strict_loads_rejects_non_backups():
    for bad in ("", "nope", "[]", '{"hello": 1}', '{"v": 1}', "123"):
        with pytest.raises(ValueError, match="not a valid DeenGuide backup"):
            U.strict_loads(bad)
    assert U.strict_loads(U.dumps(U.empty())) == U.empty()


def test_merge_adds_without_duplicating():
    a, e1 = U.add_entry(fresh(), "mine", "sad", now="2026-01-01T00:00:00+00:00")
    a, c = U.add_collection(a, "Hope")
    a, _, _ = U.add_bookmark(a, "2:153", c["id"])
    b, _ = U.add_entry(fresh(), "from backup", "hopeful", now="2026-02-01T00:00:00+00:00")
    b, c2 = U.add_collection(b, "hope")                                    # same name as mine, different id
    b, _ = U.add_collection(b, "Dua")
    b, _, _ = U.add_bookmark(b, "94:5", c2["id"])
    merged, counts = U.merge(a, b)
    assert counts == {"journal": 1, "bookmarks": 1, "collections": 1}
    assert {e["text"] for e in merged["journal"]} == {"mine", "from backup"}
    assert sorted(x["name"] for x in merged["collections"]) == ["Dua", "Favorites", "Hope"]
    moved = next(x for x in merged["bookmarks"] if x["ref"] == "quran:94:5")
    assert moved["collection"] == c["id"]                                   # remapped onto MY "Hope"
    assert U.merge(merged, merged)[1] == {"journal": 0, "bookmarks": 0, "collections": 0}
    again, counts2 = U.merge(merged, b)
    assert counts2 == {"journal": 0, "bookmarks": 0, "collections": 0} and len(again["bookmarks"]) == len(merged["bookmarks"])


def test_merge_keeps_the_newer_edit():
    a, e = U.add_entry(fresh(), "old text", now="2026-01-01T00:00:00+00:00")
    b, _ = U.update_entry(a, e["id"], "newer text", now="2026-03-01T00:00:00+00:00")
    assert U.merge(a, b)[0]["journal"][0]["text"] == "newer text"
    assert U.merge(b, a)[0]["journal"][0]["text"] == "newer text"
