"""Hybrid search = keyword (BM25) + meaning (vector), merged with weighted Reciprocal Rank Fusion.

Why both: vector search understands "I'm worried about tomorrow" ~ "trust in Allah" but can blur exact names and numbers;
keyword search nails "Bukhari 6116" or "Yusuf" but misses paraphrases. Each result records WHICH method found it
(metadata["_trace"]) so the app can show its work. Set HYBRID_SEARCH=0 to use vector search only."""
import logging
import os
from collections import defaultdict

from langchain_core.documents import Document

from . import keyword

log = logging.getLogger("deenguide.hybrid")
RRF_K = 60
POOL_FACTOR = 2                       # each method contributes 2*k candidates to the fusion
_cache: dict[str, tuple] = {}


def enabled() -> bool:
    return os.getenv("HYBRID_SEARCH", "1") != "0"


def weights() -> tuple[float, float]:
    def w(name):
        try:
            return max(0.0, float(os.getenv(name, "1.0")))
        except ValueError:
            return 1.0
    return w("HYBRID_VECTOR_WEIGHT"), w("HYBRID_KEYWORD_WEIGHT")


def invalidate(collection: str | None = None) -> None:
    """Forget cached keyword indexes (call after new documents are added)."""
    _cache.pop(collection, None) if collection else _cache.clear()


def _index(collection, signature_fn, docs_fn) -> keyword.BM25Index:
    sig = signature_fn(collection)
    hit = _cache.get(collection)
    if hit and hit[0] == sig:
        return hit[1]
    idx = keyword.BM25Index(docs_fn(collection))
    _cache[collection] = (sig, idx)
    return idx


def _copy(doc: Document) -> Document:
    return Document(page_content=doc.page_content, metadata=dict(doc.metadata))


def fuse(vector_docs, keyword_pairs, k: int, w_vec: float = 1.0, w_kw: float = 1.0) -> list[Document]:
    """Weighted RRF over the two ranked lists; returns copies annotated with a `_trace`."""
    info: dict[str, dict] = {}
    score: dict[str, float] = defaultdict(float)
    order: list[str] = []
    for rank, d in enumerate(vector_docs, 1):
        i = d.metadata["id"]
        if i not in info:
            info[i] = {"doc": d, "v": None, "k": None, "ks": 0.0}
            order.append(i)
        info[i]["v"] = rank
        score[i] += w_vec / (RRF_K + rank)
    for rank, (d, s) in enumerate(keyword_pairs, 1):
        i = d.metadata["id"]
        if i not in info:
            info[i] = {"doc": d, "v": None, "k": None, "ks": 0.0}
            order.append(i)
        info[i]["k"], info[i]["ks"] = rank, s
        score[i] += w_kw / (RRF_K + rank)
    out = []
    for i in sorted(order, key=lambda x: (-score[x], order.index(x)))[:k]:
        d = _copy(info[i]["doc"])
        d.metadata["_trace"] = {
            "methods": [m for m, r in (("vector", info[i]["v"]), ("keyword", info[i]["k"])) if r],
            "vector_rank": info[i]["v"], "keyword_rank": info[i]["k"],
            "keyword_score": round(info[i]["ks"], 3), "fused": round(score[i], 5)}
        out.append(d)
    return out


def search(collection, query, k, flt, *, vector_fn, signature_fn, docs_fn) -> list[Document]:
    """vector_fn(collection, query, n, filter) -> docs;  signature_fn(collection) -> cheap change marker;
    docs_fn(collection) -> every approved doc (only called when the index must be (re)built)."""
    pool = k * POOL_FACTOR
    try:
        vec = vector_fn(collection, query, pool, flt)
    except Exception as e:                       # e.g. embedding model unavailable: keyword search still works
        log.warning("vector search failed (%s); using keyword search only", type(e).__name__)
        vec = []
    try:
        kw = _index(collection, signature_fn, docs_fn).search(query, pool, flt)
    except Exception as e:
        log.warning("keyword search failed (%s); using vector search only", type(e).__name__)
        kw = []
    w_vec, w_kw = weights()
    return fuse(vec, kw, k, w_vec, w_kw)
