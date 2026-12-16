"""Document-publication workflow with human approval (Requirement 5 + Elective 2).

validate -> extract -> propose -> review (interrupt, durable) -> index | reject
"""
import hashlib
import json
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import config, hybrid, ingest, llm, prompts
from .schemas import DocumentProposal

ALLOWED = {".pdf", ".txt", ".md"}


class AdminState(TypedDict, total=False):
    file_path: str
    doc_name: str
    pages: list[dict]
    file_meta: dict
    proposal: dict
    decision: dict
    status: str
    error: str


def validate_node(state: AdminState) -> dict:
    p = Path(state["file_path"])
    if not p.exists() or p.suffix.lower() not in ALLOWED:
        return {"status": "invalid", "error": f"Unsupported or missing file (allowed: {sorted(ALLOWED)})."}
    if p.stat().st_size > config.MAX_UPLOAD_MB * 1024 * 1024:
        return {"status": "invalid", "error": f"File larger than {config.MAX_UPLOAD_MB} MB."}
    return {"doc_name": p.name, "status": "validated"}


def extract_node(state: AdminState) -> dict:
    pages, meta = ingest.extract_pages(Path(state["file_path"]))
    if sum(len(x["text"].strip()) for x in pages) < 200:
        return {"status": "invalid", "error": "Too little extractable text (scanned PDF? run OCR first)."}
    return {"pages": pages, "file_meta": meta}


def propose_node(state: AdminState) -> dict:
    excerpt = "\n".join(p["text"] for p in state["pages"][:4])[:6000]
    prop = (prompts.PROPOSE_DOC | llm.structured(DocumentProposal)).invoke(
        {"doc_name": state["doc_name"], "excerpt": excerpt})
    return {"proposal": prop.model_dump(), "status": "awaiting_review"}


def review_node(state: AdminState) -> dict:
    # Execution pauses here; state is checkpointed. Resume with Command(resume={...}).
    decision = interrupt({
        "doc_name": state["doc_name"],
        "proposal": state["proposal"],
        "num_pages": len(state["pages"]),
        "preview": state["pages"][0]["text"][:1500],
    })
    return {"decision": decision}


def index_node(state: AdminState) -> dict:
    """The publish_approved_content tool: only reachable after explicit approval."""
    from .vectorstore import get_store
    d, prop = state["decision"], state["proposal"]
    meta = {"approved": True, "reviewer": d.get("reviewer", "unknown"),
            "doc_type": prop["doc_type"], "title": prop["title"][:200]}
    docs = ingest.chunk_pages(state["pages"], state["doc_name"], meta)
    get_store("reference_docs").add_documents(docs, ids=[x.metadata["id"] for x in docs])
    hybrid.invalidate("reference_docs")
    return {"status": f"published ({len(docs)} chunks)"}


def reject_node(state: AdminState) -> dict:
    return {"status": "rejected"}


def route_after_validate(state: AdminState) -> str:
    return "invalid" if state["status"] == "invalid" else "extract"


def route_after_extract(state: AdminState) -> str:
    return "invalid" if state.get("status") == "invalid" else "propose"


def route_after_review(state: AdminState) -> str:
    return "index" if state["decision"].get("approved") is True else "reject"


def build_admin_graph(checkpointer):
    g = StateGraph(AdminState)
    for n, f in [("validate", validate_node), ("extract", extract_node), ("propose", propose_node),
                 ("review", review_node), ("index", index_node), ("reject", reject_node)]:
        g.add_node(n, f)
    g.add_edge(START, "validate")
    g.add_conditional_edges("validate", route_after_validate, {"invalid": END, "extract": "extract"})
    g.add_conditional_edges("extract", route_after_extract, {"invalid": END, "propose": "propose"})
    g.add_edge("propose", "review")
    g.add_conditional_edges("review", route_after_review, {"index": "index", "reject": "reject"})
    g.add_edge("index", END)
    g.add_edge("reject", END)
    return g.compile(checkpointer=checkpointer)


# ---- durable list of pending reviews (survives restarts, like the checkpoints) ----
def _load() -> list[str]:
    return json.loads(config.PENDING_FILE.read_text()) if config.PENDING_FILE.exists() else []


def add_pending(thread_id: str):
    config.PENDING_FILE.write_text(json.dumps(sorted(set(_load()) | {thread_id})))


def remove_pending(thread_id: str):
    config.PENDING_FILE.write_text(json.dumps([t for t in _load() if t != thread_id]))


def list_pending() -> list[str]:
    return _load()
