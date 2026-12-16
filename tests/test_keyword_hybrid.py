import json
import pytest
from langchain_core.documents import Document

from deenguide import config, hybrid, ingest, keyword as K, retrieval, stories


def D(i, text, **meta):
    return Document(page_content=text, metadata={"id": i, "approved": True, **meta})


CORPUS = [
    D("quran:2:153", "Indeed, Allah is with the patient.", source_type="quran", ref="2:153", surah_name="Al-Baqara"),
    D("quran:12:4", "Joseph said to his father, I saw eleven stars.", source_type="quran", ref="12:4", surah_name="Yusuf"),
    D("hadith:sahih-al-bukhari:6094", "Truthfulness leads to righteousness.", source_type="hadith",
      collection="Sahih al-Bukhari", number="6094", book="Good Manners"),
    D("hadith:sahih-muslim:2999", "Wonderful is the affair of the believer; patience in hardship.", source_type="hadith",
      collection="Sahih Muslim", number="2999", book="Zuhd"),
    D("doc:1", "A short glossary of patience, trust and gratitude.", source_type="reference_doc", doc_name="Glossary", page=1),
]


# ---------------------------------------------------------------- tokenizer
def test_tokenize_stems_and_drops_stopwords():
    assert K.tokenize("She worried; he's forgiving the worries") == ["worry", "forgiv", "worry"]
    assert K.tokenize("The Prophet's patience") == ["prophet", "patienc"]
    assert K.tokenize("") == [] and K.tokenize(None) == []
    assert K.tokenize("of the and to") == []                                   # only stopwords
    assert K.stem("forgive") == K.stem("forgiving")


@pytest.mark.parametrize("a,b", [("worry", "worries"), ("worried", "worry"), ("forgive", "forgiving"),
                                 ("patience", "patience"), ("hardships", "hardship")])
def test_inflections_match(a, b):
    assert K.stem(a) == K.stem(b)


def test_verse_references_become_special_tokens():
    assert "quran2x153" in K.query_tokens("what is 2:153?") and "153" not in K.query_tokens("what is 2:153?")
    assert "quran2x153" in K.query_tokens("quran 2 : 153")
    assert K.query_tokens("hadith 6116") == ["hadith", "6116"]


# ---------------------------------------------------------------- BM25
def test_bm25_finds_exact_words_names_and_numbers():
    ix = K.BM25Index(CORPUS)
    top = lambda q: [d.metadata["id"] for d, _ in ix.search(q, 3)][:1]
    assert top("patient") == ["quran:2:153"]
    assert top("yusuf") == ["quran:12:4"]                       # surah name from metadata
    assert top("2:153") == ["quran:2:153"]                      # reference token
    assert top("bukhari truthful") == ["hadith:sahih-al-bukhari:6094"]
    assert top("hadith 2999") == ["hadith:sahih-muslim:2999"]    # hadith number from metadata
    assert top("glossary") == ["doc:1"]


def test_bm25_returns_nothing_for_paraphrases_with_no_shared_words():
    assert K.BM25Index(CORPUS).search("worries about tomorrow", 5) == []


def test_bm25_ranking_prefers_rarer_and_repeated_terms():
    ix = K.BM25Index([D("a", "patience patience patience"), D("b", "patience and trust"), D("c", "trust trust trust"),
                      D("d", "gratitude")])
    ids = [d.metadata["id"] for d, _ in ix.search("patience", 4)]
    assert ids == ["a", "b"]
    assert ix.idf(K.stem("gratitude")) > ix.idf(K.stem("patience"))        # a rarer word counts for more


def test_bm25_is_deterministic_limits_k_and_handles_empty():
    ix = K.BM25Index([D(str(i), "same words here") for i in range(10)])
    r1, r2 = ix.search("words", 4), ix.search("words", 4)
    assert [d.metadata["id"] for d, _ in r1] == [d.metadata["id"] for d, _ in r2] == ["0", "1", "2", "3"]
    assert K.BM25Index([]).search("anything", 5) == [] and ix.search("", 5) == [] and ix.search("zzzz", 5) == []


def test_where_filters_equality_in_and_and():
    m = {"approved": True, "collection": "Sahih Muslim"}
    assert K.matches_where(m, None) and K.matches_where(m, {"approved": True})
    assert not K.matches_where(m, {"approved": False})
    assert K.matches_where(m, {"$and": [{"approved": True}, {"collection": {"$in": ["Sahih Muslim"]}}]})
    assert not K.matches_where(m, {"$and": [{"approved": True}, {"collection": {"$in": ["Sahih al-Bukhari"]}}]})
    ix = K.BM25Index(CORPUS)
    flt = retrieval.build_where({"collection": {"$in": ["Sahih Muslim"]}})
    ids = [d.metadata["id"] for d, _ in ix.search("patience truthful", 5, flt)]
    assert ids == ["hadith:sahih-muslim:2999"]


def test_unapproved_documents_are_filtered_out():
    docs = [D("x", "patience", approved=False), D("y", "patience")]
    assert [d.metadata["id"] for d, _ in K.BM25Index(docs).search("patience", 5, {"approved": True})] == ["y"]


# ---------------------------------------------------------------- fusion
def vec(*ids):
    return [D(i, "v") for i in ids]


def kw(*ids):
    return [(D(i, "k"), 5.0 - n) for n, i in enumerate(ids)]


def test_fuse_prefers_sources_found_by_both_methods():
    out = hybrid.fuse(vec("a", "b", "c"), kw("c", "d", "a"), 4)
    ids = [d.metadata["id"] for d in out]
    assert ids[:2] == ["a", "c"] and set(ids) == {"a", "b", "c", "d"}
    t = {d.metadata["id"]: d.metadata["_trace"] for d in out}
    assert t["a"]["methods"] == ["vector", "keyword"] and t["a"]["vector_rank"] == 1 and t["a"]["keyword_rank"] == 3
    assert t["b"]["methods"] == ["vector"] and t["b"]["keyword_rank"] is None
    assert t["d"]["methods"] == ["keyword"] and t["d"]["vector_rank"] is None and t["d"]["keyword_score"] > 0


def test_fuse_respects_k_weights_and_never_mutates_inputs():
    v, k = vec("a", "b"), kw("c", "d")
    assert len(hybrid.fuse(v, k, 3)) == 3
    assert hybrid.fuse(v, k, 1)[0].metadata["id"] in ("a", "c")
    assert hybrid.fuse(v, k, 4, w_vec=1, w_kw=0)[0].metadata["id"] == "a"
    assert hybrid.fuse(v, k, 4, w_vec=0, w_kw=1)[0].metadata["id"] == "c"
    assert "_trace" not in v[0].metadata and "_trace" not in k[0][0].metadata
    assert hybrid.fuse([], [], 5) == []


def test_fuse_with_only_one_method():
    assert [d.metadata["id"] for d in hybrid.fuse(vec("a", "b"), [], 5)] == ["a", "b"]
    assert [d.metadata["id"] for d in hybrid.fuse([], kw("x", "y"), 5)] == ["x", "y"]


def run_search(query="patience", k=3, vector_fn=None, docs=CORPUS, flt=None, sig=lambda c: len(CORPUS)):
    hybrid.invalidate()
    return hybrid.search("quran", query, k, flt or {"approved": True},
                         vector_fn=vector_fn or (lambda c, q, n, f: [CORPUS[3], CORPUS[0]]),
                         signature_fn=sig, docs_fn=lambda c: docs)


def test_search_combines_both_methods():
    out = run_search("patient hardship")
    methods = {d.metadata["id"]: d.metadata["_trace"]["methods"] for d in out}
    assert methods["quran:2:153"] == ["vector", "keyword"] or "keyword" in methods["quran:2:153"]
    assert any(len(m) == 2 for m in methods.values())


def test_search_survives_a_failing_vector_search():
    def boom(*a):
        raise RuntimeError("embedding model not available")
    out = run_search("yusuf", vector_fn=boom)
    assert [d.metadata["id"] for d in out] == ["quran:12:4"] and out[0].metadata["_trace"]["methods"] == ["keyword"]


def test_search_survives_a_failing_keyword_index():
    out = hybrid.search("quran", "x", 3, {"approved": True}, vector_fn=lambda *a: [CORPUS[0]],
                        signature_fn=lambda c: 1, docs_fn=lambda c: 1 / 0)
    assert [d.metadata["id"] for d in out] == ["quran:2:153"] and out[0].metadata["_trace"]["methods"] == ["vector"]


def test_index_is_cached_and_rebuilt_only_when_the_collection_changes():
    hybrid.invalidate(); built = []
    def docs(c):
        built.append(1); return CORPUS
    args = dict(vector_fn=lambda *a: [], docs_fn=docs)
    hybrid.search("quran", "patient", 3, None, signature_fn=lambda c: 5, **args)
    hybrid.search("quran", "patient", 3, None, signature_fn=lambda c: 5, **args)
    assert len(built) == 1
    hybrid.search("quran", "patient", 3, None, signature_fn=lambda c: 6, **args)         # a document was added
    assert len(built) == 2
    hybrid.invalidate("quran"); hybrid.search("quran", "patient", 3, None, signature_fn=lambda c: 6, **args)
    assert len(built) == 3


def test_weights_come_from_the_environment(monkeypatch):
    assert hybrid.weights() == (1.0, 1.0)
    monkeypatch.setenv("HYBRID_VECTOR_WEIGHT", "2"); monkeypatch.setenv("HYBRID_KEYWORD_WEIGHT", "0.5")
    assert hybrid.weights() == (2.0, 0.5)
    monkeypatch.setenv("HYBRID_VECTOR_WEIGHT", "junk"); monkeypatch.setenv("HYBRID_KEYWORD_WEIGHT", "-3")
    assert hybrid.weights() == (1.0, 0.0)


def test_retrieve_switches_between_hybrid_and_vector_only(monkeypatch):
    calls = {"vec": 0, "hyb": 0}
    monkeypatch.setattr(retrieval, "_vector_search", lambda c, q, k, f: calls.__setitem__("vec", calls["vec"] + 1) or [CORPUS[0]])
    monkeypatch.setattr(hybrid, "search", lambda *a, **k: calls.__setitem__("hyb", calls["hyb"] + 1) or [CORPUS[0]])
    monkeypatch.setenv("HYBRID_SEARCH", "0")
    assert not hybrid.enabled(); retrieval.retrieve("quran", "x"); assert calls == {"vec": 1, "hyb": 0}
    monkeypatch.setenv("HYBRID_SEARCH", "1")
    assert hybrid.enabled(); retrieval.retrieve("quran", "x"); assert calls == {"vec": 1, "hyb": 1}


def test_evidence_carries_the_trace():
    d = D("quran:2:153", "Indeed, Allah is with the patient.", source_type="quran", ref="2:153", surah_name="Al-Baqara",
          _trace={"methods": ["vector", "keyword"], "vector_rank": 1})
    e = retrieval.to_evidence(d)
    assert e["trace"]["methods"] == ["vector", "keyword"] and "_trace" not in e["extra"]
    assert retrieval.to_evidence(D("quran:2:153", "x", source_type="quran", ref="2:153", surah_name="S"))["trace"] == {}


# ---------------------------------------------------------------- on the REAL curated data
@pytest.fixture(scope="module")
def real_indexes():
    q = ingest.load_quran(config.DATA_DIR / "quran.json")
    import tempfile, pathlib
    tmp = pathlib.Path(tempfile.mkdtemp()) / "s.json"
    tmp.write_text(json.dumps(stories.story_verses_for_rag(), ensure_ascii=False), encoding="utf-8")
    have = {d.metadata["id"] for d in q}
    q += [d for d in ingest.load_quran(tmp) if d.metadata["id"] not in have]
    return K.BM25Index(q), K.BM25Index(ingest.load_hadith(config.DATA_DIR / "hadith.json"))


def test_keyword_search_on_real_data_finds_names_numbers_and_topics(real_indexes):
    quran, hadith = real_indexes
    top = lambda ix, q: ix.search(q, 3)[0][0].metadata["id"]
    assert top(quran, "2:153") == "quran:2:153" and top(quran, "yusuf brothers well").startswith("quran:12:")
    assert top(hadith, "intentions") == "hadith:sahih-al-bukhari:1"
    assert top(hadith, "bukhari 6116") == "hadith:sahih-al-bukhari:6116"


def test_keyword_only_recall_on_the_evaluation_set_has_a_floor(real_indexes):
    """Keyword search alone covers most direct questions; the rest (paraphrases) are what meaning search is for."""
    quran, hadith = real_indexes
    cases = json.loads((config.ROOT / "eval" / "eval_set.json").read_text(encoding="utf-8"))
    tot = hit = 0
    for c in cases:
        if c["expected_behavior"] not in ("answer", "followup") or not c["expected_ids"]:
            continue
        got = {d.metadata["id"] for ix in (quran, hadith) for d, _ in ix.search(c["turns"][-1], 3)}
        tot += 1; hit += bool(got & set(c["expected_ids"]))
    assert tot >= 30 and hit / tot >= 0.55, (hit, tot)      # measured: 23/36 = 64%
