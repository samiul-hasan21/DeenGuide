import json
import pytest
from langgraph.checkpoint.memory import MemorySaver

from test_graph_wiring import EV, FakeTool, ask, stubs  # noqa: F401  (stubs is a fixture)
from deenguide import cards, content, graph, ingest, llm, reader, stories, ui_extras as X
from deenguide.evaluation import citation_errors, source_index
from deenguide.schemas import FinalAnswer, RetrievalGrade


# ---------------------------------------------------------------- the data
def test_story_data_is_complete_and_consistent():
    data = stories.load()
    assert len(data) >= 20 and len({s["id"] for s in data}) == len(data) and len({s["title"] for s in data}) == len(data)
    for s in data:
        assert s["group"] in stories.GROUPS and s["title"].strip() and s["aliases"] and s["themes"]
        assert 150 <= len(s["summary"]) <= 750, (s["id"], len(s["summary"]))
        assert s["passages"] or s["hadith"], s["id"]
        for p in s["passages"]:
            assert p["title"].strip() and stories.passage_verses(p)
        for hid in s["hadith"]:
            assert content.resolve_ref(hid), (s["id"], hid)
    assert {s["group"] for s in data} == set(stories.GROUPS)


def test_every_passage_resolves_to_real_verses_with_matching_text():
    for s in stories.load():
        for p in s["passages"]:
            sn, a, b = stories.parse_range(p["quran"])
            verses = stories.passage_verses(p)
            assert [v["a"] for v in verses] == list(range(a, b + 1))
            assert all(v["ar"].strip() and v["en"].strip() for v in verses)
            assert verses[0]["en"] == reader.get_surah(sn)["verses"][a - 1]["en"]


@pytest.mark.parametrize("text,expected", [("12:4-20", (12, 4, 20)), ("9:40", (9, 40, 40)), (" 2:30-39 ", (2, 30, 39))])
def test_parse_range(text, expected):
    assert stories.parse_range(text) == expected


@pytest.mark.parametrize("bad", ["", "abc", "12", "12:20-4", "12:0-3", "12:4-9999", "999:1-2", "12:4-5-6"])
def test_parse_range_rejects(bad):
    with pytest.raises(ValueError):
        stories.parse_range(bad)


def test_story_verses_for_the_search_index():
    rows = stories.story_verses_for_rag()
    refs = [f"quran:{r['surah']}:{r['ayah']}" for r in rows]
    assert len(refs) == len(set(refs)) > 300 and "quran:12:4" in refs and "quran:9:40" in refs
    for r in rows:
        assert set(r) == {"surah", "ayah", "surah_name", "arabic", "translation", "translation_source"}
        assert r["translation"] == reader.get_surah(r["surah"])["verses"][r["ayah"] - 1]["en"]
    # the same loader the chat index uses accepts them
    import tempfile, pathlib
    tmp = pathlib.Path(tempfile.mkdtemp()) / "s.json"; tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    docs = ingest.load_quran(tmp)
    assert len(docs) == len(rows) and docs[0].metadata["id"].startswith("quran:") and docs[0].metadata["approved"] is True


# ---------------------------------------------------------------- evidence for chat
def test_evidence_matches_the_verified_sources_exactly():
    idx = source_index()
    for s in stories.load():
        evs = stories.evidence_for(s)
        assert citation_errors(evs, idx) == [], s["id"]
        assert [e["id"] for e in evs if e["source_type"] == "quran"] == stories.key_refs(s)


def test_long_hadith_are_cited_not_pasted():
    s = stories.get("ukhdud")
    assert not any(e["source_type"] == "hadith" for e in stories.evidence_for(s))
    assert stories.long_hadith_titles(s) == ["Sahih Muslim 3005"]
    short = stories.get("hijrah_cave")
    assert any(e["id"] == "hadith:sahih-al-bukhari:3653" for e in stories.evidence_for(short))
    assert stories.long_hadith_titles(short) == []


def test_first_ref_and_stories_for_evidence():
    assert stories.first_ref(stories.get("yusuf")) == "quran:12:4"
    assert stories.first_ref(stories.get("three_cave")) == "hadith:sahih-al-bukhari:2215"
    found = stories.stories_for_evidence([{"id": "quran:12:60"}, {"id": "quran:12:61"}, {"id": "quran:2:153"},
                                          {"id": "hadith:sahih-al-bukhari:3470"}])
    assert [s["id"] for s in found] == ["yusuf", "killer_99"]
    assert stories.stories_for_evidence([]) == []


# ---------------------------------------------------------------- understanding the question
@pytest.mark.parametrize("text,sid", [
    ("Tell me the story of Prophet Yusuf", "yusuf"), ("story of Joseph", "yusuf"), ("Story of Moses", "musa"),
    ("who was Noah?", "nuh"), ("tell me about Jesus", "isa_maryam"), ("story of Maryam", "isa_maryam"),
    ("tell me the story of Abraham and the fire", "ibrahim"), ("story of Musa and Khidr", "musa_khidr"),
    ("tell me about the people of the cave", "kahf_cave"), ("story of the three men in the cave", "three_cave"),
    ("story of prophet job", "ayyub"), ("tell me about Solomon", "sulaiman"), ("the story of Yunus and the whale", "yunus"),
    ("story of the leper and the blind man", "three_tested"), ("what is the story of Dhul-Qarnayn", "dhulqarnayn"),
    ("tell me about the first revelation", "hira"), ("story of the man who killed 99 people", "killer_99"),
    ("Tell me the story of Adam", "adam"), ("story of Luqman", "luqman"), ("story of the thirsty dog", "dog_well"),
    ("TELL ME THE STORY OF PROPHET NUH!!!", "nuh"), ("Story of Zakariya", "zakariya_yahya"),
])
def test_story_questions_are_recognised(text, sid):
    assert stories.match_question(text) == sid


@pytest.mark.parametrize("text", [
    "What does the Quran say about patience?", "story of my job", "tell me about patience", "who was the first caliph",
    "Joseph", "the story behind sabr", "what is zakat", "tell me about my day", "hello", "", None,
    "I am sad about my job",
])
def test_other_questions_are_not_story_requests(text):
    assert stories.match_question(text) is None


def test_every_full_title_is_recognised_as_its_own_story():
    for s in stories.load():
        assert stories.match_question(f"Tell me the story of {s['title']}") == s["id"], s["title"]


def test_list_requests_and_index():
    for t in ("What stories do you have?", "islamic stories", "stories of the prophets", "list of stories", "prophet stories"):
        assert stories.is_list_request(t), t
    assert not stories.is_list_request("tell me about patience")
    md = stories.index_markdown()
    assert all(s["title"] in md for s in stories.load()) and "Stories tab" in md


# ---------------------------------------------------------------- the chat answers them directly
def no_llm(monkeypatch):
    def boom(schema):
        raise AssertionError(f"no model should be needed for a story request ({schema.__name__})")
    monkeypatch.setattr(llm, "structured", boom)
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([]) for c in ("quran", "hadith", "reference_docs")})


def test_chat_tells_a_story_without_any_model_call(monkeypatch):
    no_llm(monkeypatch)
    r = ask(graph.build_chat_graph(MemorySaver()), "Tell me the story of Prophet Yusuf")
    t = r["final_text"]
    assert "### 📖 Prophet Yusuf (Joseph)" in t and stories.get("yusuf")["summary"] in t
    assert "Quran 12:4 (Surah Yusuf)" in t and "Quran 12:58" in t and "### Sources" in t
    assert "**Stories** tab" in t and "written for DeenGuide" in t
    assert [e["id"] for e in r["shown"]] == stories.key_refs(stories.get("yusuf"))
    assert r["last_refs"] == r["shown"]                         # so "what does the first verse mean?" still works
    assert citation_errors(r["shown"], source_index()) == []


def test_chat_story_with_short_hadith_shows_the_hadith_text(monkeypatch):
    no_llm(monkeypatch)
    t = ask(graph.build_chat_graph(MemorySaver()), "story of Abu Bakr in the cave")["final_text"]
    assert "Sahih al-Bukhari 3653" in t and "What do you think of two" in t and "Quran 9:40" in t


def test_chat_story_with_a_long_hadith_points_to_the_stories_tab(monkeypatch):
    no_llm(monkeypatch)
    t = ask(graph.build_chat_graph(MemorySaver()), "tell me the story of the people of the trench")["final_text"]
    assert "Sahih Muslim 3005" in t and "full text in the Stories tab" in t


def test_chat_lists_stories(monkeypatch):
    no_llm(monkeypatch)
    t = ask(graph.build_chat_graph(MemorySaver()), "what stories do you have?")["final_text"]
    assert "Prophet Yusuf (Joseph)" in t and "The man who repented" in t


def test_story_requests_do_not_disturb_normal_questions(stubs, monkeypatch):
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([EV]) for c in ("quran", "hadith", "reference_docs")})
    g = graph.build_chat_graph(MemorySaver())
    assert "Quran 2:153" in ask(g, "I feel anxious")["final_text"]
    assert "Stories** tab" not in ask(g, "what does the quran say about patience")["final_text"]


def test_normal_answers_point_to_related_stories(stubs, monkeypatch):
    ev = {**EV, "id": "quran:12:60", "citation": "Quran 12:60 (Surah Yusuf)"}
    monkeypatch.setattr(graph, "TOOLS", {c: FakeTool([ev]) for c in ("quran", "hadith", "reference_docs")})
    stubs[RetrievalGrade] = RetrievalGrade(relevant_ids=["quran:12:60"], sufficient=True, reasoning="ok")
    stubs[FinalAnswer] = FinalAnswer(explanation="Yusuf's brothers returned.", used_evidence_ids=["quran:12:60"], confidence=.9)
    t = ask(graph.build_chat_graph(MemorySaver()), "what happened when the brothers came back")["final_text"]
    assert "More in the **Stories** tab: Prophet Yusuf (Joseph)" in t


# ---------------------------------------------------------------- the Stories tab
def test_story_page_html():
    h = cards.story_html(stories.get("yusuf"))
    assert "Prophet Yusuf (Joseph)" in h and "written for DeenGuide" in h and "12:4" in h and 'dir="rtl"' in h
    assert h.count("<details open>") == 1 and h.count("<details>") == 3          # only the first passage starts open
    hh = cards.story_html(stories.get("three_cave"))
    assert "Hadith" in hh and "Sahih al-Bukhari 2215" in hh and "sunnah.com" in hh


def test_story_page_escapes_everything(monkeypatch):
    evil = dict(stories.get("yusuf"), title="<script>x</script>", summary="<img src=x onerror=1>", themes=["<b>"])
    h = cards.story_html(evil)
    assert "<script>" not in h and "<img" not in h and "&lt;script&gt;" in h


def test_every_story_renders():
    import html
    for s in stories.load():
        page = cards.story_html(s)
        assert html.escape(s["title"]) in page and html.escape(s["summary"]) in page, s["id"]
        assert page.count("<details") >= len(s["passages"]) + len(s["hadith"])      # a hadith also holds a collapsible Arabic section


def test_story_tab_handlers():
    upd, html = X.on_story_group("Hadith stories")
    ids = [v for _, v in upd["choices"]]
    assert ids and upd["value"] == ids[0] and all(stories.get(i)["group"] == "Hadith stories" for i in ids)
    assert stories.get(ids[0])["title"] in html
    assert len(X.on_story_group("all")[0]["choices"]) == len(stories.load())
    assert "Prophet Yusuf" in X.on_story_pick("yusuf")
    assert isinstance(X.on_story_pick("nope"), dict)                               # unknown id: no crash, no change
    pick, h = X.on_story_random("Prophets")
    assert stories.get(pick["value"])["group"] == "Prophets" and stories.get(pick["value"])["title"] in h
    ref, tabs, edit = X.on_story_reflect("yusuf")
    assert ref == "quran:12:4" and tabs.selected == "journal" and edit == ""
    assert X.on_story_reflect("three_cave")[0] == "hadith:sahih-al-bukhari:2215"
    assert X.on_story_reflect("nope")[0] != "quran:12:4"
