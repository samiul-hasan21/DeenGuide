"""Gradio UI: Chat tab (streaming, saved chats, source filters) + Reviewer tab."""
import time
import traceback
import uuid

import gradio as gr
from langgraph.types import Command

from deenguide import config
from deenguide.admin_graph import (add_pending, build_admin_graph, list_pending, remove_pending)
from deenguide.chat_service import export_markdown, load_history, reveal_steps, stream_chat
from deenguide.conversations import ConversationStore, new_thread_id
from deenguide.filters import HADITH_COLLECTIONS, SOURCE_LABELS, SOURCES, normalize_filters
from deenguide.graph import build_chat_graph
from deenguide.persistence import sqlite_checkpointer

chat_graph = build_chat_graph(sqlite_checkpointer(config.CHAT_DB))
admin_graph = build_admin_graph(sqlite_checkpointer(config.ADMIN_DB))
store = ConversationStore(config.STORAGE_DIR / "conversations.sqlite")


# ----------------------------------------------------------------------------- chat
def respond(message, history, thread_id, sources, hadith_books):
    """Generator: shows live pipeline status, then reveals the validated answer."""
    message = (message or "").strip()
    history = list(history or [])
    if not message:
        yield history, "", thread_id, gr.update()
        return
    filters = normalize_filters({"sources": sources, "hadith_collections": hadith_books})
    history.append({"role": "user", "content": message})
    if not filters["sources"]:
        history.append({"role": "assistant",
                        "content": "⚠️ Please turn on at least one source (and a hadith book if Hadith is on)."})
        yield history, "", thread_id, gr.update()
        return
    store.ensure(thread_id)
    store.set_title_if_default(thread_id, message)
    history.append({"role": "assistant", "content": "⏳ Starting…"})
    yield history, "", thread_id, gr.update()
    try:
        final = ""
        for ev in stream_chat(chat_graph, thread_id, message, filters):
            if ev["type"] == "status":
                history[-1]["content"] = f"⏳ {ev['text']}"
                yield history, "", thread_id, gr.update()
            else:
                final = ev["text"]
        for part in reveal_steps(final):
            history[-1]["content"] = part
            yield history, "", thread_id, gr.update()
            time.sleep(0.02)
    except Exception as e:  # both models down, vector store missing, ...
        traceback.print_exc()                       # full cause is printed in the terminal
        history[-1]["content"] = (f"⚠️ Something went wrong: `{type(e).__name__}`. "
                                  "Details are in the terminal window.")
    store.touch(thread_id)
    yield history, "", thread_id, gr.update(choices=store.choices(), value=thread_id)


def new_chat():
    return [], new_thread_id(), "", gr.update(value=None), None


def load_chat(thread_id):
    if not thread_id:
        return gr.update(), gr.update(), gr.update()
    return load_history(chat_graph, thread_id), thread_id, store.title(thread_id)


def delete_chat(thread_id):
    if not thread_id:
        return gr.update(), gr.update(), gr.update(), gr.update()
    store.delete(thread_id)
    deleter = getattr(chat_graph.checkpointer, "delete_thread", None)
    if deleter:
        try:
            deleter(thread_id)
        except Exception:
            traceback.print_exc()
    return [], new_thread_id(), "", gr.update(choices=store.choices(), value=None)


def rename_chat(thread_id, title):
    if thread_id:
        store.rename(thread_id, title)
    return gr.update(choices=store.choices(), value=thread_id or None)


def export_chat(thread_id):
    if not thread_id or not store.title(thread_id):
        return None
    path = export_markdown(load_history(chat_graph, thread_id), store.title(thread_id),
                           config.STORAGE_DIR / "exports")
    return str(path)


# ----------------------------------------------------------------------------- reviewer
def _interrupt_payload(cfg):
    snap = admin_graph.get_state(cfg)
    if snap.tasks and snap.tasks[0].interrupts:
        return snap.tasks[0].interrupts[0].value
    return None


def submit_doc(file_path):
    if not file_path:
        return "Upload a file first.", gr.update()
    thread_id = f"admin-{uuid.uuid4().hex[:8]}"
    cfg = {"configurable": {"thread_id": thread_id}, "run_name": "deenguide_admin_submit",
           "tags": ["admin"], "metadata": {"thread_id": thread_id}}
    out = admin_graph.invoke({"file_path": file_path}, cfg)
    if out.get("status") == "invalid":
        return f"❌ {out['error']}", gr.update()
    add_pending(thread_id)
    return f"Submitted. Awaiting review as `{thread_id}`.", gr.update(choices=list_pending(), value=thread_id)


def load_review(thread_id):
    if not thread_id:
        return "No pending review selected."
    p = _interrupt_payload({"configurable": {"thread_id": thread_id}})
    if not p:
        return "Nothing awaiting review for this ID."
    pr = p["proposal"]
    flags = "\n".join(f"- {f}" for f in pr["risk_flags"]) or "- none flagged"
    return (f"### {pr['title']}  \n`{p['doc_name']}` · {p['num_pages']} pages · type: **{pr['doc_type']}**\n\n"
            f"**Summary:** {pr['summary']}\n\n**Topics:** {', '.join(pr['topics'])}\n\n"
            f"**Risk flags:**\n{flags}\n\n**Preview:**\n> {p['preview'][:800]}")


def decide(thread_id, approved, reviewer, token, notes):
    if token != config.REVIEWER_TOKEN:
        return "❌ Invalid reviewer token.", gr.update()
    if not thread_id or not reviewer.strip():
        return "Select a review and enter your name.", gr.update()
    cfg = {"configurable": {"thread_id": thread_id}, "run_name": "deenguide_admin_review",
           "tags": ["admin"], "metadata": {"thread_id": thread_id, "approved": approved}}
    out = admin_graph.invoke(
        Command(resume={"approved": approved, "reviewer": reviewer.strip(), "notes": notes}), cfg)
    remove_pending(thread_id)
    return f"Result: **{out['status']}**", gr.update(choices=list_pending(), value=None)


with gr.Blocks(title="DeenGuide") as demo:
    gr.Markdown("# DeenGuide\nAnswers grounded in a curated Quran, Hadith and Tafsir collection. "
                "Not a source of fatwas.")
    with gr.Tab("Chat"):
        thread = gr.State(new_thread_id())
        with gr.Row():
            with gr.Column(scale=1, min_width=260):
                saved = gr.Dropdown(choices=store.choices(), value=None, label="Saved chats",
                                    interactive=True)
                new_btn = gr.Button("＋ New chat")
                title_box = gr.Textbox(label="Chat title", placeholder="Rename this chat…")
                with gr.Row():
                    rename_btn = gr.Button("Rename")
                    del_btn = gr.Button("Delete", variant="stop")
                export_btn = gr.Button("Export chat (.md)")
                export_file = gr.File(label="Download", interactive=False)
                gr.Markdown("### Source filters")
                sources = gr.CheckboxGroup(choices=[(SOURCE_LABELS[s], s) for s in SOURCES],
                                           value=list(SOURCES), label="Search in")
                hadith_books = gr.CheckboxGroup(choices=list(HADITH_COLLECTIONS),
                                                value=list(HADITH_COLLECTIONS), label="Hadith books")
            with gr.Column(scale=3):
                bot = gr.Chatbot(type="messages", height=520)
                box = gr.Textbox(placeholder="Ask a question or describe how you feel...",
                                 show_label=False)
        demo.load(new_thread_id, None, thread)          # a fresh chat id for every browser session
        box.submit(respond, [box, bot, thread, sources, hadith_books], [bot, box, thread, saved])
        new_btn.click(new_chat, None, [bot, thread, title_box, saved, export_file])
        saved.input(load_chat, saved, [bot, thread, title_box])
        rename_btn.click(rename_chat, [thread, title_box], saved)
        del_btn.click(delete_chat, thread, [bot, thread, title_box, saved])
        export_btn.click(export_chat, thread, export_file)
    with gr.Tab("Reviewer"):
        gr.Markdown("### Submit a document (Tafsir / reference)")
        up = gr.File(file_types=[".pdf", ".txt", ".md"], type="filepath")
        status = gr.Markdown()
        pending = gr.Dropdown(choices=list_pending(), label="Pending reviews")
        gr.Button("Submit for review").click(submit_doc, up, [status, pending])
        gr.Markdown("### Review")
        details = gr.Markdown()
        pending.change(load_review, pending, details)
        who, tok = gr.Textbox(label="Reviewer name"), gr.Textbox(label="Reviewer token", type="password")
        notes = gr.Textbox(label="Notes (optional)")
        result = gr.Markdown()
        with gr.Row():
            gr.Button("Approve & publish", variant="primary").click(
                lambda t, r, k, n: decide(t, True, r, k, n), [pending, who, tok, notes], [result, pending])
            gr.Button("Reject").click(
                lambda t, r, k, n: decide(t, False, r, k, n), [pending, who, tok, notes], [result, pending])

if __name__ == "__main__":
    demo.launch(inbrowser=True)
