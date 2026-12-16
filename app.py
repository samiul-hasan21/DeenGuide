"""Gradio UI: Chat tab (streaming, saved chats, source filters) + Reviewer tab."""
import json
import time
import traceback
import uuid

import gradio as gr
from langgraph.types import Command

from deenguide import cards, config, llm, reader, suggestions, ui_extras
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
def _starter_updates():
    return tuple(gr.update(value=t, visible=True) for t in suggestions.starters())


def _suggestion_updates(items):
    items = list(items or [])[:3]
    return tuple(gr.update(value=items[i], visible=True) if i < len(items) else gr.update(visible=False)
                 for i in range(3))


def respond(message, history, thread_id, sources, hadith_books, show_trace=True):
    """Generator: shows live pipeline status, then reveals the validated answer and suggests follow-ups.
    Yields (chat, textbox, thread, saved-chats dropdown, 3 suggestion buttons)."""
    keep = (gr.update(),) * 3
    message = (message or "").strip()
    history = list(history or [])
    if not message:
        yield (history, "", thread_id, gr.update(), *keep)
        return
    filters = normalize_filters({"sources": sources, "hadith_collections": hadith_books})
    history.append({"role": "user", "content": message})
    if not filters["sources"]:
        history.append({"role": "assistant",
                        "content": "⚠️ Please turn on at least one source (and a hadith book if Hadith is on)."})
        yield (history, "", thread_id, gr.update(), *keep)
        return
    store.ensure(thread_id)
    store.set_title_if_default(thread_id, message)
    history.append({"role": "assistant", "content": "⏳ Starting…"})
    yield (history, "", thread_id, gr.update(), *keep)
    follow_ups = None
    try:
        final = ""
        for ev in stream_chat(chat_graph, thread_id, message, filters, transparency=show_trace):
            if ev["type"] == "status":
                history[-1]["content"] = f"⏳ {ev['text']}"
                yield (history, "", thread_id, gr.update(), *keep)
            else:
                final, follow_ups = ev["text"], ev.get("suggestions", [])
        for part in reveal_steps(final):
            history[-1]["content"] = part
            yield (history, "", thread_id, gr.update(), *keep)
            time.sleep(0.02)
    except Exception as e:  # both models down, vector store missing, ...
        traceback.print_exc()                       # full cause is printed in the terminal
        if isinstance(e, llm.ModelConfigError):
            history[-1]["content"] = (f"⚠️ The AI model is not set up: {e}\n\n"
                                      "Check the keys and model names in your `.env` file, then restart the app.")
        else:
            history[-1]["content"] = (f"⚠️ Something went wrong: `{type(e).__name__}`. "
                                      "Details are in the terminal window.")
    store.touch(thread_id)
    yield (history, "", thread_id, gr.update(choices=store.choices(), value=thread_id),
           *(_suggestion_updates(follow_ups) if follow_ups is not None else keep))


def new_chat():
    return [], new_thread_id(), "", gr.update(value=None), None, *_starter_updates()


def load_chat(thread_id):
    if not thread_id:
        return gr.update(), gr.update(), gr.update()
    return load_history(chat_graph, thread_id), thread_id, store.title(thread_id)


def delete_chat(thread_id):
    if not thread_id:
        return (gr.update(), gr.update(), gr.update(), gr.update(), *((gr.update(),) * 3))
    store.delete(thread_id)
    deleter = getattr(chat_graph.checkpointer, "delete_thread", None)
    if deleter:
        try:
            deleter(thread_id)
        except Exception:
            traceback.print_exc()
    return [], new_thread_id(), "", gr.update(choices=store.choices(), value=None), *_starter_updates()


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


# ----------------------------------------------------------------------------- read & listen
RECITER_CHOICES = [(label, key) for key, (label, _) in reader.RECITERS.items()]
# The "last read" mark lives in the user's own browser (localStorage), so every person has their own.
SAVE_JS = """(surah, page, ayah, reciter, en, bm) => {
  try { if (ayah !== null && ayah !== undefined && ayah !== '') {
    localStorage.setItem('deenguide_last_read', JSON.stringify(
      {surah: Number(surah), ayah: Number(ayah), saved: new Date().toISOString().slice(0, 10)})); } } catch (e) {}
  return [surah, page, ayah, reciter, en, bm]; }"""
LOAD_JS = """(box, reciter, en) => { let v = '';
  try { v = localStorage.getItem('deenguide_last_read') || ''; } catch (e) {}
  return [v, reciter, en]; }"""


def _view(surah, page, reciter, show_en, bm):
    """Render one page and return (html, page slider update, verse dropdown update)."""
    surah = int(surah)
    page = reader.clamp_page(surah, page)
    pages = reader.page_count(surah)
    nums = [v["a"] for v in reader.get_page(surah, page)]
    return (reader.render_page_html(surah, page, reciter, show_en, bm),
            gr.update(minimum=1, maximum=max(pages, 2), value=page, visible=pages > 1,
                      label=f"Page {page} of {pages}"),
            gr.update(choices=nums, value=nums[0]))


def on_surah(surah, reciter, show_en, bm):
    return _view(surah, 1, reciter, show_en, bm)


def on_page(surah, page, reciter, show_en, bm):
    return _view(surah, page, reciter, show_en, bm)


def on_step(delta):
    def step(surah, page, reciter, show_en, bm):
        return _view(surah, int(page) + delta, reciter, show_en, bm)
    return step


def on_mark(surah, page, ayah, reciter, show_en, bm):
    """Save 'last read' = this verse, in the user's own browser."""
    if ayah is None:
        return gr.update(), gr.update(), gr.update()
    new_bm = reader.make_bookmark(int(surah), int(ayah))
    return new_bm, reader.banner_markdown(new_bm), reader.render_page_html(
        int(surah), int(page), reciter, show_en, new_bm)


def _open_bookmark(bm, reciter, show_en):
    """Everything needed to show the page that contains the saved verse."""
    bm = reader.valid_bookmark(bm)
    surah, ayah = (bm["surah"], bm["ayah"]) if bm else (1, 1)
    page = reader.page_of_verse(ayah)
    html, slider, verses = _view(surah, page, reciter, show_en, bm)
    verses = gr.update(choices=verses["choices"], value=ayah)
    return surah, html, slider, verses, reader.banner_markdown(bm)


def on_resume(bm, reciter, show_en):
    if not reader.valid_bookmark(bm):
        return (gr.update(), gr.update(), gr.update(), gr.update(), reader.banner_markdown(None))
    return _open_bookmark(bm, reciter, show_en)


def _parse_saved(raw):
    try:
        return reader.valid_bookmark(json.loads(raw)) if raw else None
    except Exception:                      # corrupted browser data: start fresh instead of crashing
        return None


def on_reader_load(saved_json, reciter, show_en):
    """Opening the app: continue from the saved verse if there is one, else start at Al-Fatihah."""
    bm = _parse_saved(saved_json)
    return (*_open_bookmark(bm, reciter, show_en), bm)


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


with gr.Blocks(title="DeenGuide", head=reader.HEAD + cards.HEAD_EXTRA) as demo:
    gr.Markdown("# DeenGuide\nAnswers grounded in a curated Quran, Hadith and Tafsir collection. "
                "Not a source of fatwas.")
    store_box = gr.Textbox(visible=False)           # the person's own data (journal, bookmarks, ...)
    x = ui_extras.Extras(store_box)
    with gr.Tabs() as tabs:
        with gr.Tab("Chat", id="chat"):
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
                    show_trace = gr.Checkbox(value=True, label="Show how answers were found",
                                             info="Confidence, the searches run, and how each source was found")
                with gr.Column(scale=3):
                    bot = gr.Chatbot(type="messages", height=520)
                    box = gr.Textbox(placeholder="Ask a question or describe how you feel...",
                                     show_label=False)
                    gr.Markdown("**Try asking:**")
                    with gr.Row():
                        starts = suggestions.starters()
                        sg = [gr.Button(starts[i], size="sm", elem_id=f"dg-sugg-{i + 1}") for i in range(3)]
            demo.load(new_thread_id, None, thread)          # a fresh chat id for every browser session
            chat_in = [bot, thread, sources, hadith_books, show_trace]
            chat_out = [bot, box, thread, saved, *sg]
            box.submit(respond, [box, *chat_in], chat_out)
            for b in sg:                                    # clicking a suggestion asks it (the button's text is the question)
                b.click(respond, [b, *chat_in], chat_out)
            new_btn.click(new_chat, None, [bot, thread, title_box, saved, export_file, *sg])
            saved.input(load_chat, saved, [bot, thread, title_box])
            rename_btn.click(rename_chat, [thread, title_box], saved)
            del_btn.click(delete_chat, thread, [bot, thread, title_box, saved, *sg])
            export_btn.click(export_chat, thread, export_file)
        with gr.Tab("Today", id="today"):
            x.build_today()
        with gr.Tab("Read & Listen", id="read"):
            bookmark = gr.State(None)                      # this session's copy of the mark
            saved_json = gr.Textbox(visible=False)         # carries the browser's saved mark in on page load
            gr.HTML(reader.AUDIO_PLAYER_HTML)
            banner = gr.Markdown(reader.banner_markdown(None))
            with gr.Row():
                surah_dd = gr.Dropdown(choices=reader.surah_choices(), value=1, label="Surah", scale=3)
                reciter_dd = gr.Dropdown(choices=RECITER_CHOICES, value=reader.DEFAULT_RECITER,
                                         label="Reciter", scale=2)
                english_cb = gr.Checkbox(value=True, label="Show English", scale=1)
            with gr.Row():
                prev_btn = gr.Button("◀ Previous page", elem_id="dg-prev-btn")
                page_slider = gr.Slider(1, 2, value=1, step=1, label="Page", visible=False)
                next_btn = gr.Button("Next page ▶", elem_id="dg-next-btn")
            page_html = gr.HTML()
            with gr.Row():
                verse_dd = gr.Dropdown(choices=[1], value=1, label="Verse on this page", scale=2)
                mark_btn = gr.Button("📍 Mark as last read", variant="primary", scale=2)
                resume_btn = gr.Button("Continue where I left off", scale=2)
            x.build_reader_extras()
            gr.Markdown(reader.CREDITS_MARKDOWN)

            view_in = [surah_dd, page_slider, reciter_dd, english_cb, bookmark]
            view_out = [page_html, page_slider, verse_dd]
            demo.load(on_reader_load, [saved_json, reciter_dd, english_cb],
                      [surah_dd, page_html, page_slider, verse_dd, banner, bookmark], js=LOAD_JS)
            surah_dd.input(on_surah, [surah_dd, reciter_dd, english_cb, bookmark], view_out)
            reciter_dd.input(on_page, view_in, view_out)
            english_cb.input(on_page, view_in, view_out)
            page_slider.release(on_page, view_in, view_out)
            prev_btn.click(on_step(-1), view_in, view_out)
            next_btn.click(on_step(+1), view_in, view_out)
            mark_btn.click(on_mark, [surah_dd, page_slider, verse_dd, reciter_dd, english_cb, bookmark],
                           [bookmark, banner, page_html], js=SAVE_JS)
            resume_btn.click(on_resume, [bookmark, reciter_dd, english_cb],
                             [surah_dd, page_html, page_slider, verse_dd, banner])
        with gr.Tab("Stories", id="stories"):
            x.build_stories()
        with gr.Tab("Quiz", id="quiz"):
            x.build_quiz()
        with gr.Tab("Journal", id="journal"):
            x.build_journal()
        with gr.Tab("Bookmarks", id="bookmarks"):
            x.build_bookmarks()
        with gr.Tab("Reviewer", id="reviewer"):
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
    x.wire(demo, tabs, surah_dd, verse_dd)

if __name__ == "__main__":
    demo.launch(inbrowser=True)
