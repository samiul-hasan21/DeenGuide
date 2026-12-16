"""Keyword search (BM25), written from scratch so it needs no extra package.

BM25 finds exact words and names ("Bukhari", "Yusuf", "2:153"), which meaning-based (vector) search can miss;
vector search finds paraphrases that share no words. DeenGuide combines both (see hybrid.py)."""
import math
import re
from collections import Counter, defaultdict

from langchain_core.documents import Document

STOPWORDS = frozenset(
    "a an the and or but if of to in on at by for with from as is are was were be been being am do does did not no nor so "
    "than that this these those it its he she they them his her their you your we our us i me my who whom which what when "
    "where why how all any each few more most other some such only own same too very can will just should would could may "
    "might also into over under again further then once here there about above below up down out off al".split())
_WORD = re.compile(r"[a-z0-9]+(?:['’][a-z]+)?")
_REF = re.compile(r"\b(\d{1,3})\s*:\s*(\d{1,3})\b")
_SUFFIXES = ("ingly", "edly", "ing", "ied", "ies", "ed", "es", "s", "ly")


def stem(word: str) -> str:
    """A deliberately tiny stemmer: enough to match worry/worries/worried and forgive/forgiving."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            word = word[: -len(suf)] + ("y" if suf in ("ied", "ies") else "")
            break
    if word.endswith("e") and len(word) > 4:
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    out = []
    for m in _WORD.finditer((text or "").lower()):
        w = re.split(r"['’]", m.group())[0]            # allah's -> allah, don't -> don
        if w and w not in STOPWORDS:
            out.append(stem(w))
    return out


def query_tokens(query: str) -> list[str]:
    """Words, plus a special token for verse references like 2:153."""
    refs = [f"quran{s}x{a}" for s, a in _REF.findall(query or "")]
    return refs + tokenize(_REF.sub(" ", query or ""))


def doc_tokens(doc: Document) -> list[str]:
    """The text plus the names a person might type: surah name, hadith book/number, verse reference."""
    m, extra = doc.metadata or {}, []
    if m.get("source_type") == "quran" and ":" in str(m.get("ref", "")):
        s, a = str(m["ref"]).split(":", 1)
        extra.append(f"quran{s}x{a}")
    elif m.get("source_type") == "hadith":
        extra += tokenize(f"hadith {m.get('collection', '')} {m.get('book', '')}")
        digits = re.sub(r"\D", "", str(m.get("number", "")))
        if digits:
            extra.append(digits)
    for key in ("surah_name", "doc_name", "title"):
        extra += tokenize(str(m.get(key, "")))
    return tokenize(_REF.sub(" ", doc.page_content or "")) + extra


def matches_where(meta: dict, where: dict | None) -> bool:
    """Evaluates the small filter language we send to Chroma: equality, $in and $and."""
    if not where:
        return True
    if "$and" in where:
        return all(matches_where(meta, w) for w in where["$and"])
    for key, cond in where.items():
        val = meta.get(key)
        if isinstance(cond, dict):
            if "$in" in cond and val not in cond["$in"]:
                return False
            if "$eq" in cond and val != cond["$eq"]:
                return False
        elif val != cond:
            return False
    return True


class BM25Index:
    def __init__(self, docs, k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = list(docs), k1, b
        self.tf: list[Counter] = []
        self.dl: list[int] = []
        self.df: Counter = Counter()
        self.inv: dict[str, list[int]] = defaultdict(list)
        for i, d in enumerate(self.docs):
            toks = doc_tokens(d)
            counts = Counter(toks)
            self.tf.append(counts)
            self.dl.append(len(toks))
            for t in counts:
                self.df[t] += 1
                self.inv[t].append(i)
        self.n = len(self.docs)
        self.avgdl = (sum(self.dl) / self.n) if self.n else 0.0

    def idf(self, term: str) -> float:
        n = self.df.get(term, 0)
        return math.log(1 + (self.n - n + 0.5) / (n + 0.5))

    def search(self, query: str, k: int = 10, where: dict | None = None) -> list[tuple[Document, float]]:
        scores: dict[int, float] = defaultdict(float)
        for term in set(query_tokens(query)):
            postings = self.inv.get(term)
            if not postings:
                continue
            idf = self.idf(term)
            for i in postings:
                f = self.tf[i][term]
                norm = f + self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl)
                scores[i] += idf * f * (self.k1 + 1) / norm
        out = []
        for i, s in sorted(scores.items(), key=lambda x: (-x[1], x[0])):
            if matches_where(self.docs[i].metadata, where):
                out.append((self.docs[i], s))
                if len(out) >= k:
                    break
        return out
