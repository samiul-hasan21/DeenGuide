"""Streaming + history helpers shared by the Gradio app and the CLI.

Streaming design: pipeline PROGRESS is streamed for real (node-by-node), and the finished answer
is then revealed progressively. We deliberately do NOT stream raw model tokens, because the answer
must pass citation/safety validation BEFORE anyone sees it."""
import re
from pathlib import Path

from langchain_core.messages import HumanMessage

from .filters import normalize_filters

STATUS = {
    "rewrite": "Understanding your question…",
    "classify": "Checking what kind of question this is…",
    "retrieve": "Searching the sources…",
    "grade": "Checking which sources are relevant…",
    "broaden": "Not enough yet, widening the search…",
    "generate": "Writing an explanation from the evidence…",
    "validate": "Verifying citations and safety…",
}


def stream_chat(graph, thread_id: str, question: str, filters: dict | None = None, transparency: bool = True):
    """Yield {"type": "status", "node", "text"} while the graph runs, then one {"type": "final", "text"}."""
    cfg = {"configurable": {"thread_id": thread_id}, "run_name": "deenguide_chat",
           "tags": ["chat"], "metadata": {"thread_id": thread_id}}
    inputs = {"question": question, "messages": [HumanMessage(question)],
              "filters": normalize_filters(filters), "transparency": bool(transparency)}
    final, suggestions = "", None
    for chunk in graph.stream(inputs, cfg, stream_mode="updates"):
        for node, update in chunk.items():
            if node in STATUS:
                yield {"type": "status", "node": node, "text": STATUS[node]}
            if isinstance(update, dict) and update.get("final_text"):
                final = update["final_text"]
            if isinstance(update, dict) and update.get("suggestions") is not None:
                suggestions = update["suggestions"]
    if not final or suggestions is None:
        values = graph.get_state(cfg).values
        final = final or values.get("final_text", "")
        suggestions = values.get("suggestions", []) if suggestions is None else suggestions
    yield {"type": "final", "text": final, "suggestions": suggestions or []}


def reveal_steps(text: str, words_per_step: int = 6) -> list[str]:
    """Cumulative prefixes of `text` (word-aligned) for a progressive reveal; last item == text."""
    parts = re.findall(r"\S+\s*", text)
    steps = ["".join(parts[: i]) for i in range(words_per_step, len(parts), words_per_step)]
    return steps + [text]


def load_history(graph, thread_id: str) -> list[dict]:
    """Rebuild the chat transcript for a saved thread from the checkpointer."""
    state = graph.get_state({"configurable": {"thread_id": thread_id}})
    msgs = (state.values or {}).get("messages", [])
    return [{"role": "user" if m.type == "human" else "assistant", "content": str(m.content)}
            for m in msgs]


def export_markdown(history: list[dict], title: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_")[:40] or "chat"
    lines = [f"# {title}", ""]
    for m in history:
        lines += [f"**{'You' if m['role'] == 'user' else 'DeenGuide'}:**", "", m["content"], ""]
    path = out_dir / f"deenguide_{safe}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
