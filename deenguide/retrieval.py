"""Retrieval + RAG-Fusion (Elective 1) + the three tools (Requirement 3)."""
from collections import defaultdict
from langchain_core.documents import Document
from langchain_core.tools import tool
from . import config, hybrid


def build_where(extra: dict | None = None) -> dict:
    """Chroma metadata filter: always approved content, plus optional extra equality/$in conditions."""
    conds = [{"approved": True}] + [{k: v} for k, v in (extra or {}).items()]
    return conds[0] if len(conds) == 1 else {"$and": conds}


def _vector_search(collection: str, query: str, k: int, flt: dict) -> list[Document]:
    from .vectorstore import get_store
    return get_store(collection).similarity_search(query, k=k, filter=flt)


def _signature(collection: str):
    """A cheap marker that changes when documents are added (so the keyword index is rebuilt)."""
    from .vectorstore import get_store
    store = get_store(collection)
    try:
        return store._collection.count()
    except Exception:
        return len(store.get(include=[])["ids"])


def _all_docs(collection: str) -> list[Document]:
    from .vectorstore import get_store
    data = get_store(collection).get(where={"approved": True}, include=["documents", "metadatas"])
    return [Document(page_content=t, metadata=m) for t, m in zip(data["documents"], data["metadatas"])]


def retrieve(collection: str, query: str, k: int = config.RETRIEVAL_K,
             where: dict | None = None) -> list[Document]:
    """Hybrid (keyword + meaning) search by default; HYBRID_SEARCH=0 gives vector-only."""
    flt = build_where(where)
    if hybrid.enabled():
        return hybrid.search(collection, query, k, flt, vector_fn=_vector_search,
                             signature_fn=_signature, docs_fn=_all_docs)
    return _vector_search(collection, query, k, flt)


def _key(item) -> str:
    return item["id"] if isinstance(item, dict) else item.metadata["id"]


def reciprocal_rank_fusion(rankings: list[list], k: int = 60) -> list:
    """score(d) = sum over lists of 1 / (k + rank). Items: Documents or evidence dicts."""
    scores: dict[str, float] = defaultdict(float)
    items: dict[str, object] = {}
    for ranking in rankings:
        for rank, d in enumerate(ranking, start=1):
            scores[_key(d)] += 1.0 / (k + rank)
            items.setdefault(_key(d), d)
    return [items[i] for i in sorted(scores, key=scores.get, reverse=True)]


def citation_for(m: dict) -> str:
    if m["source_type"] == "quran":
        return f"Quran {m['ref']}" + (f" (Surah {m['surah_name']})" if m.get("surah_name") else "")
    if m["source_type"] == "hadith":
        return f"{m['collection']}, Hadith {m['number']}"
    return f"{m['doc_name']}, p.{m['page']}"


def to_evidence(d: Document) -> dict:
    m = d.metadata
    return {
        "id": m["id"], "source_type": m["source_type"], "citation": citation_for(m),
        "text": d.page_content, "arabic": m.get("arabic", ""), "trace": dict(m.get("_trace", {})),
        "extra": {k: m[k] for k in ("grade", "translation_source", "source_url") if m.get(k)},
    }


def _tool_search(collection: str, query: str, k: int, where: dict | None = None) -> list[dict]:
    return [to_evidence(d) for d in retrieve(collection, query, k, where)]


@tool
def search_quran(query: str, k: int = 5) -> list[dict]:
    """Semantic search over the curated Quran verse collection."""
    return _tool_search("quran", query, k)


@tool
def search_hadith(query: str, k: int = 5, collections: list[str] | None = None) -> list[dict]:
    """Semantic search over curated Sahih al-Bukhari / Sahih Muslim hadith.
    `collections` optionally restricts the search to specific hadith books."""
    where = {"collection": {"$in": collections}} if collections else None
    return _tool_search("hadith", query, k, where)


@tool
def search_reference_docs(query: str, k: int = 5) -> list[dict]:
    """Semantic search over reviewer-approved Tafsir and reference documents."""
    return _tool_search("reference_docs", query, k)


TOOLS = {"quran": search_quran, "hadith": search_hadith, "reference_docs": search_reference_docs}
