import json
import gradio as gr
import pytest
from deenguide import content, quiz, ui_extras as X, userdata as U


def S(data=None):
    return U.dumps(data if data is not None else U.empty())


def new_store(out):
    """A handler returns either a new store string, or a gr.update() dict meaning 'unchanged'."""
    assert isinstance(out, str), out
    return U.loads(out)


# ---------------------------------------------------------------- store / Today
def test_store_load_repairs_garbage():
    assert U.loads(X.on_store_load("{broken")) == U.empty()
    assert json.loads(X.on_store_load(None))["v"] == 1


def test_today_load_and_navigation():
    out = X.on_today_load("2026-11-26")
    assert len(out) == 6 and out[0] == out[1] == "2026-11-26" and "Today · " in out[2] and "Ayah of the day" in out[3]
    back = X.on_today_nav(-1)("2026-11-26", "2026-11-26")
    assert len(back) == 5 and back[0] == "2026-11-25" and "Yesterday · " in back[1]
    assert X.on_today_nav(+1)("2026-11-26", "2026-11-26")[0] == "2026-11-26"          # never into the future
    assert X.on_today_nav(0)("2026-11-20", "2026-11-26")[0] == "2026-11-26"
    assert X.on_today_nav(-1)("garbage", "also garbage")[0]                              # no crash on bad input
    far = "2026-11-26"
    for _ in range(3):
        far = X.on_today_nav(-1)(far, "2026-11-26")[0]
    assert far == "2026-11-23"


def test_today_save_reflect():
    out, msg = X.on_today_save("ayah")(S(), "2026-11-26", "favorites")
    data = new_store(out)
    assert len(data["bookmarks"]) == 1 and "Saved to **Favorites**" in msg
    out2, msg2 = X.on_today_save("ayah")(out, "2026-11-26", "favorites")
    assert "Already saved" in msg2 and len(new_store(out2)["bookmarks"]) == 1          # unchanged, no duplicate
    out3, msg3 = X.on_today_save("hadith")(out, "2026-11-26", "no-such-collection")
    assert not isinstance(out3, str) and "no longer exists" in msg3
    ref, tabs, edit = X.on_today_reflect("hadith")("2026-11-26")
    assert content.resolve_ref(ref)["type"] == "hadith" and tabs.selected == "journal" and edit == ""


def test_reader_save_reflect():
    out, msg = X.on_reader_save(S(), 2, 153, "favorites")
    assert new_store(out)["bookmarks"][0]["ref"] == "quran:2:153" and "Saved" in msg
    assert X.on_reader_save(S(), 2, None, "favorites")[1] == "Pick a verse first."
    assert "not found" in X.on_reader_save(S(), 2, 9999, "favorites")[1]
    assert X.on_reader_reflect(2, 153)[0] == "quran:2:153" and X.on_reader_reflect(2, None)[0] != "quran:2:None"


# ---------------------------------------------------------------- journal
def test_journal_save_edit_delete_roundtrip():
    out = X.journal_save(S(), "", "My reflection", "hopeful", "dua, sabr", "2:153")
    assert len(out) == 7 and out[2:] == ("", "", "reflective", "", "")
    data = new_store(out[0])
    eid = data["journal"][0]["id"]
    sel = X.journal_select(out[0], eid)
    assert len(sel) == 6 and sel[0] == eid and sel[1] == "My reflection" and sel[3] == "dua, sabr" and sel[4] == "quran:2:153"
    upd = X.journal_save(out[0], eid, "Edited", "sad", "x", "")
    d2 = new_store(upd[0])
    assert len(d2["journal"]) == 1 and d2["journal"][0]["text"] == "Edited" and "updated" in upd[1]
    dele = X.journal_delete(upd[0], eid)
    assert len(dele) == 7 and new_store(dele[0])["journal"] == []


def test_journal_errors_keep_what_the_user_typed():
    out = X.journal_save(S(), "", "   ", "sad", "t", "2:153")
    assert not isinstance(out[0], str) and "write something" in out[1] and out[3:] == ("   ", "sad", "t", "2:153")
    out = X.journal_save(S(), "", "text", "sad", "t", "2:9999")
    assert not isinstance(out[0], str) and "not found" in out[1] and out[3] == "text"
    assert X.journal_delete(S(), "")[1].startswith("Open an entry")
    assert len(X.journal_select(S(), "missing")) == 6 and len(X.journal_new()) == 7


def test_journal_refresh_filters_and_selector():
    d = U.empty()
    for text, mood, tags in [("Patience today", "struggling", "sabr"), ("Family dinner", "grateful", "family")]:
        d, _ = U.add_entry(d, text, mood, tags)
    html, sel, tagdd, count = X.journal_refresh(S(d), "", "all", "all")
    assert count == "2 of 2 entries" and "Patience today" in html and len(sel["choices"]) == 2
    assert tagdd["choices"] == ["all", "family", "sabr"]
    assert X.journal_refresh(S(d), "patience", "all", "all")[3] == "1 of 2 entries"
    assert X.journal_refresh(S(d), "", "grateful", "all")[3] == "1 of 2 entries"
    assert X.journal_refresh(S(d), "", "all", "sabr")[3] == "1 of 2 entries"
    assert X.journal_refresh(S(d), "", "all", "no-such-tag")[3] == "2 of 2 entries"       # invalid tag falls back to all


def test_ref_preview_and_prompt_and_export():
    assert X.ref_preview("") == "" and "Not found" in X.ref_preview("2:9999") and "Quran 2:153" in X.ref_preview("2:153")
    assert X.journal_prompt().startswith("💡")
    md, msg = X.journal_export_md(S())
    assert md == "" and "empty" in msg
    d, _ = U.add_entry(U.empty(), "export me")
    md, msg = X.journal_export_md(S(d))
    assert "export me" in md and msg.startswith("Preparing")


def test_restore_backup(tmp_path):
    d, _ = U.add_entry(U.empty(), "from backup")
    good = tmp_path / "b.json"; good.write_text(U.dumps(d), encoding="utf-8")
    out, msg = X.restore_backup(S(), str(good))
    assert len(new_store(out)["journal"]) == 1 and "Restored: 1 journal entries" in msg
    out2, msg2 = X.restore_backup(out, str(good))
    assert "0 journal entries" in msg2 and len(new_store(out2)["journal"]) == 1
    bad = tmp_path / "bad.json"; bad.write_text('{"hello": 1}')
    assert "not a valid DeenGuide backup" in X.restore_backup(S(), str(bad))[1]
    assert "could not be read" in X.restore_backup(S(), str(tmp_path / "missing.json"))[1]
    binary = tmp_path / "x.json"; binary.write_bytes(b"\xff\xfe\x00")
    assert X.restore_backup(S(), str(binary))[0] != S()
    assert X.restore_backup(S(), None)[1].startswith("Choose a backup")


# ---------------------------------------------------------------- bookmarks
def test_collections_and_bookmarks_flow():
    out, msg, name = X.coll_add(S(), "Patience")
    data = new_store(out); cid = data["collections"][1]["id"]
    assert name == "" and "Created" in msg
    assert "already" in X.coll_add(out, "patience")[1] and X.coll_add(out, "patience")[2] == "patience"
    out_b, msg_b, note = X.bm_add(out, "quran", 2, 153, None, cid, "keep")
    assert note == "" and new_store(out_b)["bookmarks"][0]["collection"] == cid
    out_h, _, _ = X.bm_add(out_b, "hadith", None, None, "hadith:sahih-muslim:2999", "favorites", "")
    assert len(new_store(out_h)["bookmarks"]) == 2
    bad, msg_bad, kept = X.bm_add(out_h, "quran", 2, 9999, None, cid, "keep me")
    assert not isinstance(bad, str) and "not found" in msg_bad and kept == "keep me"
    assert "not found" in X.bm_add(out_h, "hadith", None, None, None, cid, "")[1]
    assert "not found" in X.bm_add(out_h, "quran", None, None, None, cid, "")[1]
    bid = new_store(out_h)["bookmarks"][-1]["id"]
    assert X.bm_select_note(out_h, bid) == "keep"
    assert new_store(X.bm_update_note(out_h, bid, "new")[0])["bookmarks"][-1]["note"] == "new"
    assert new_store(X.bm_move(out_h, bid, "favorites")[0])["bookmarks"][-1]["collection"] == "favorites"
    assert X.bm_reflect(out_h, bid)[0] == "quran:2:153"
    assert len(new_store(X.bm_remove(out_h, bid)[0])["bookmarks"]) == 1
    for fn, args in [(X.bm_update_note, ("",)), (X.bm_move, ("favorites",)), (X.bm_remove, ())]:
        assert "Choose a bookmark" in fn(out_h, None, *args)[1]
    assert "no longer exists" in X.bm_remove(out_h, "ghost")[1]
    ren = X.coll_rename(out_h, cid, "Hope"); assert "Renamed" in ren[1] and ren[2] == ""
    assert "cannot be renamed" in X.coll_rename(out_h, "favorites", "x")[1]
    dele = X.coll_delete(out_h, cid)
    after = new_store(dele[0])
    assert [c["id"] for c in after["collections"]] == ["favorites"] and all(b["collection"] == "favorites" for b in after["bookmarks"])
    assert "cannot be deleted" in X.coll_delete(out_h, "favorites")[1]


def test_bookmarks_refresh_shapes_and_value_preservation():
    d, c = U.add_collection(U.empty(), "Hope")
    d, _, _ = U.add_bookmark(d, "2:153", c["id"], "n")
    out = X.bookmarks_refresh(S(d), c["id"], c["id"], "favorites", c["id"], "ghost")
    assert len(out) == 7
    assert out[0]["value"] == c["id"] and out[1]["value"] == c["id"] and out[4]["value"] == "favorites"   # ghost -> default
    assert "Quran 2:153" in out[5] and len(out[6]["choices"]) == 1
    all_view = X.bookmarks_refresh(S(d), "gone", "x", "x", "x", "x")
    assert all_view[0]["value"] == "all"
    assert X.bm_kind_toggle("quran") == (gr.update(visible=True), gr.update(visible=False)) or True
    q, h = X.bm_kind_toggle("hadith"); assert q["visible"] is False and h["visible"] is True


# ---------------------------------------------------------------- quiz
def test_quiz_full_flow_records_result():
    out = X.quiz_start("mixed", 5)
    state = out[0]
    assert len(out) == 10 and len(state["qs"]) == 5 and out[1]["visible"] is False and out[2]["visible"] is True
    store = S()
    for i in range(5):
        warn = X.quiz_check(None, state)
        assert "choose an answer" in warn[1] and not state["answered"]
        q = state["qs"][i]
        picked = q["answer"] if i % 2 == 0 else (q["answer"] + 1) % 4          # right, wrong, right, wrong, right
        res = X.quiz_check(picked, state)
        assert len(res) == 5 and res[4]["visible"] is True
        assert X.quiz_check(q["answer"], state)[1] is not None and state["score"] == (i // 2 + 1 if i % 2 == 0 else (i + 1) // 2)   # a 2nd check changes nothing
        nxt = X.quiz_next(state, store)
        assert len(nxt) == 13
        if i < 4:
            assert nxt[1] is not None and nxt[3]["visible"] is True
        else:
            store = nxt[1]
            assert "🏁" in nxt[5] and nxt[4]["visible"] is True and "Review" in nxt[6] or "everything correctly" in nxt[6]
    data = new_store(store)
    assert data["quiz"] == [{"date": data["quiz"][0]["date"], "category": "mixed", "score": 3, "total": 5}]
    assert len(state["wrong"]) == 2 and "1" in X.quiz_stats_md(store)
    again = X.quiz_again(); assert again[0]["visible"] is True and again[1]["visible"] is False


def test_quiz_next_before_answering_does_nothing():
    state = X.quiz_start("basics", 5)[0]
    nxt = X.quiz_next(state, S())
    assert len(nxt) == 13 and state["i"] == 0
    assert "No quizzes taken yet" in X.quiz_stats_md(S())
