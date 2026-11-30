"""Document loading, chunking, metadata (RAG steps 1-5)."""
import hashlib
import json
from pathlib import Path
from langchain_core.documents import Document
from . import config


def _slug(s: str) -> str:
    return "".join(c.lower() if c.isalnum() else "-" for c in s).strip("-")


def load_quran(path: Path) -> list[Document]:
    """JSON list of {surah, ayah, surah_name, arabic, translation, translation_source}."""
    docs = []
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        ref = f"{r['surah']}:{r['ayah']}"
        docs.append(Document(
            page_content=r["translation"],
            metadata={
                "id": f"quran:{ref}", "source_type": "quran", "ref": ref,
                "surah_name": r.get("surah_name", ""), "arabic": r["arabic"],
                "translation_source": r.get("translation_source", "UNSPECIFIED"),
                "approved": True,
            }))
    return docs


def load_hadith(path: Path) -> list[Document]:
    """JSON list of {collection, number, book, arabic, text, grade, source_url}."""
    docs = []
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        hid = f"hadith:{_slug(r['collection'])}:{r['number']}"
        docs.append(Document(
            page_content=r["text"],
            metadata={
                "id": hid, "source_type": "hadith", "collection": r["collection"],
                "number": str(r["number"]), "book": r.get("book", ""),
                "arabic": r.get("arabic", ""), "grade": r.get("grade", ""),
                "source_url": r.get("source_url", ""),
                "translation_source": r.get("translation_source", ""), "approved": True,
            }))
    return docs


def extract_pages(path: Path) -> tuple[list[dict], dict]:
    """Return ([{page, text}], file_metadata) for .pdf / .txt / .md."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import fitz  # PyMuPDF
        with fitz.open(path) as pdf:
            pages = [{"page": i + 1, "text": p.get_text()} for i, p in enumerate(pdf)]
            meta = {k: v for k, v in (pdf.metadata or {}).items() if v}
        return pages, meta
    return [{"page": 1, "text": path.read_text(encoding="utf-8", errors="ignore")}], {}


def chunk_pages(pages: list[dict], doc_name: str, extra_meta: dict) -> list[Document]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
    doc_key = hashlib.sha1(
        (doc_name + "".join(p["text"][:200] for p in pages)).encode()).hexdigest()[:10]
    out = []
    for p in pages:
        for i, chunk in enumerate(splitter.split_text(p["text"])):
            out.append(Document(
                page_content=chunk,
                metadata={
                    "id": f"doc:{doc_key}:{p['page']}:{i}", "source_type": "reference_doc",
                    "doc_name": doc_name, "page": p["page"], **extra_meta,
                }))
    return out


def ingest_all() -> dict:
    from .vectorstore import get_store
    counts = {}
    jobs = [("quran", config.DATA_DIR / "quran.json", load_quran),
            ("hadith", config.DATA_DIR / "hadith.json", load_hadith)]
    for name, path, loader in jobs:
        if path.exists():
            docs = loader(path)
            if docs:
                get_store(name).add_documents(docs, ids=[d.metadata["id"] for d in docs])
            counts[name] = len(docs)
        else:
            counts[name] = f"missing ({path.name})"
    from . import stories
    story_rows = stories.story_verses_for_rag()
    if story_rows:                                  # same ids as quran.json verses, so nothing is duplicated
        tmp = config.STORAGE_DIR / "story_verses.json"
        tmp.write_text(json.dumps(story_rows, ensure_ascii=False), encoding="utf-8")
        docs = load_quran(tmp)
        get_store("quran").add_documents(docs, ids=[d.metadata["id"] for d in docs])
        counts["story_verses"] = len(docs)
    ref_docs = []
    for f in sorted((config.DATA_DIR / "reference_docs").glob("*")):
        if f.suffix.lower() in {".pdf", ".txt", ".md"}:
            pages, _ = extract_pages(f)
            ref_docs += chunk_pages(pages, f.name, {"approved": True, "reviewer": "bootstrap"})
    if ref_docs:
        get_store("reference_docs").add_documents(
            ref_docs, ids=[d.metadata["id"] for d in ref_docs])
    counts["reference_docs"] = len(ref_docs)
    return counts
