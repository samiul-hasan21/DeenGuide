"""Gradio wiring for Today, Quiz, Journal and Bookmarks (plus two small buttons on Read & Listen).

All personal data is ONE JSON string kept in a hidden box and mirrored to the browser's localStorage, so it never
touches the server. Every handler takes that string, changes it with the pure functions in userdata.py and returns it."""
import random
from datetime import timedelta

import gradio as gr

from . import cards, content, daily, quiz, reader, stories
from . import userdata as U

# ---------------------------------------------------------------------------- browser-side JavaScript
LOAD_STORE_JS = """(raw) => { let v = '';
  try { v = localStorage.getItem('deenguide_user_v1') || ''; } catch (e) {} return [v]; }"""
PERSIST_JS = """(v) => { try { const k = 'deenguide_user_v1'; const old = localStorage.getItem(k);
  if (old) { try { JSON.parse(old); } catch (e) { localStorage.setItem(k + '_corrupt_backup', old); } }
  localStorage.setItem(k, v); } catch (e) {} }"""
LOCAL_DAY_JS = """(d) => { const x = new Date(); const p = n => String(n).padStart(2, '0');
  return [x.getFullYear() + '-' + p(x.getMonth() + 1) + '-' + p(x.getDate())]; }"""
DOWNLOAD_BACKUP_JS = """(v) => { const d = new Date().toISOString().slice(0, 10);
  window.dgDownload('deenguide-backup-' + d + '.json', v || '', 'application/json'); }"""
DOWNLOAD_MD_JS = """(v) => { if (!v) return; const d = new Date().toISOString().slice(0, 10);
  window.dgDownload('deenguide-journal-' + d + '.md', v, 'text/markdown'); }"""

MOOD_CHOICES = [(label, key) for key, label in U.MOODS.items()]


def _hadith_choices():
    out = []
    for h in content.curated_hadith():
        body = " ".join(h["text"].split(":", 1)[-1].split())[:60] if h["text"].startswith("Narrated") else " ".join(h["text"].split())[:60]
        out.append((f"{h['collection']} {h['number']} · {body}…", h["id"]))
    return out


HADITH_CHOICES = _hadith_choices()


def coll_choices(data, with_all=False):
    ch = [(c["name"], c["id"]) for c in data["collections"]]
    return ([("All bookmarks", "all")] + ch) if with_all else ch


def _keep(value, choices, default):
    return value if value in {v for _, v in choices} else default


def _collection_names(data):
    return {c["id"]: c["name"] for c in data["collections"]}


# ---------------------------------------------------------------------------- store
def on_store_load(raw):
    return U.dumps(U.loads(raw))


def _save_ref(store_json, ref, coll_id, note=""):
    data = U.loads(store_json)
    try:
        data, b, created = U.add_bookmark(data, ref, coll_id or U.FAVORITES_ID, note)
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}"
    name = U.get_collection(data, b["collection"])["name"]
    return U.dumps(data), (f"⭐ Saved to **{name}**." if created else f"Already saved in **{name}**.")


# ---------------------------------------------------------------------------- Today
def render_today(day, today):
    a, h = daily.daily_ayah(day), daily.daily_hadith(day)
    return (f"### {daily.day_label(day, today)}",
            cards.daily_card("Ayah of the day", content.resolve_ref(a["ref"])),
            cards.daily_card("Hadith of the day", content.resolve_ref(h["id"])),
            f"💡 **Reflection question:** {daily.reflection_prompt(day)}")


def on_today_load(local_day):
    today = daily.parse_day(local_day)
    return (today.isoformat(), today.isoformat(), *render_today(today, today))


def on_today_nav(delta):
    def nav(day_text, today_text):
        today = daily.parse_day(today_text)
        day = daily.parse_day(day_text, today)
        day = today if delta == 0 else min(day + timedelta(days=delta), today)       # never into the future
        day = max(day, today - timedelta(days=730))
        return (day.isoformat(), *render_today(day, today))
    return nav


def _today_ref(day_text, kind):
    day = daily.parse_day(day_text)
    return daily.daily_ayah(day)["ref"] if kind == "ayah" else daily.daily_hadith(day)["id"]


def on_today_save(kind):
    def save(store_json, day_text, coll_id):
        return _save_ref(store_json, _today_ref(day_text, kind), coll_id)
    return save


def on_today_reflect(kind):
    def reflect(day_text):
        return _today_ref(day_text, kind), gr.Tabs(selected="journal"), ""
    return reflect


# ---------------------------------------------------------------------------- Read & Listen extras
def on_reader_save(store_json, surah, ayah, coll_id):
    if ayah is None:
        return gr.update(), "Pick a verse first."
    return _save_ref(store_json, content.quran_ref(int(surah), int(ayah)), coll_id)


def on_reader_reflect(surah, ayah):
    if ayah is None:
        return gr.update(), gr.update(), gr.update()
    return content.quran_ref(int(surah), int(ayah)), gr.Tabs(selected="journal"), ""


# ---------------------------------------------------------------------------- Journal
def ref_preview(text):
    if not (text or "").strip():
        return ""
    info = content.resolve_ref(text)
    if not info:
        return "⚠️ Not found. Type a verse like **2:153**."
    return f"📎 **{info['title']}**\n\n> {info['en'][:240]}"


def journal_refresh(store_json, query, mood, tag):
    data = U.loads(store_json)
    tags = ["all"] + U.all_tags(data)
    tag = tag if tag in tags else "all"
    entries = U.search_entries(data, query, mood, tag)
    selector = [(f"{e['created'][:10]} · {' '.join(e['text'].split())[:42]}", e["id"]) for e in entries]
    return (cards.journal_list_html(entries, content.resolve_ref),
            gr.update(choices=selector, value=None), gr.update(choices=tags, value=tag),
            f"{len(entries)} of {len(data['journal'])} entries")


def journal_save(store_json, edit_id, text, mood, tags, ref):
    data = U.loads(store_json)
    try:
        if edit_id and U.get_entry(data, edit_id):
            data, _ = U.update_entry(data, edit_id, text, mood, tags, ref)
            msg = "✅ Entry updated."
        else:
            data, _ = U.add_entry(data, text, mood, tags, ref)
            msg = "✅ Entry saved. It is stored only in this browser."
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}", edit_id, text, mood, tags, ref
    return U.dumps(data), msg, "", "", "reflective", "", ""


def journal_select(store_json, entry_id):
    e = U.get_entry(U.loads(store_json), entry_id) if entry_id else None
    if not e:
        return gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update()
    return (e["id"], e["text"], e["mood"], ", ".join(e["tags"]), e["ref"] or "",
            f"✏️ Editing the entry from {e['created'][:10]}. Press **Save entry** to update it.")


def journal_delete(store_json, edit_id):
    data = U.loads(store_json)
    if not edit_id or not U.get_entry(data, edit_id):
        return gr.update(), "Open an entry from the list first, then press Delete.", edit_id, gr.update(), gr.update(), gr.update(), gr.update()
    return U.dumps(U.delete_entry(data, edit_id)), "🗑️ Entry deleted.", "", "", "reflective", "", ""


def journal_new():
    return "", "", "reflective", "", "", "", gr.update(value=None)


def journal_prompt():
    return f"💡 {random.choice(daily.PROMPTS)}"


def journal_export_md(store_json):
    md = U.journal_markdown(U.loads(store_json))
    return md, ("Preparing your download…" if md else "Your journal is empty, so there is nothing to export.")


def restore_backup(store_json, path):
    if not path:
        return gr.update(), "Choose a backup file first."
    try:
        with open(path, encoding="utf-8") as f:
            other = U.strict_loads(f.read())
    except (OSError, UnicodeDecodeError):
        return gr.update(), "⚠️ That file could not be read."
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}"
    merged, n = U.merge(U.loads(store_json), other)
    return U.dumps(merged), (f"✅ Restored: {n['journal']} journal entries, {n['bookmarks']} bookmarks, "
                             f"{n['collections']} collections added. Nothing was overwritten.")


# ---------------------------------------------------------------------------- Bookmarks
def bookmarks_refresh(store_json, view, target, move_to, today_coll, reader_coll):
    data = U.loads(store_json)
    with_all, plain = coll_choices(data, True), coll_choices(data)
    view = _keep(view, with_all, "all")
    shown = U.bookmarks_in(data, view)
    names = _collection_names(data)
    selector = []
    for b in shown:
        info = content.resolve_ref(b["ref"])
        if info:
            selector.append((f"{info['title']}" + (f" · {b['note'][:30]}" if b["note"] else ""), b["id"]))
    dd = lambda value: gr.update(choices=plain, value=_keep(value, plain, U.FAVORITES_ID))
    return (gr.update(choices=with_all, value=view), dd(target), dd(move_to), dd(today_coll), dd(reader_coll),
            cards.bookmarks_list_html(shown, names, content.resolve_ref), gr.update(choices=selector, value=None))


def coll_add(store_json, name):
    try:
        data, c = U.add_collection(U.loads(store_json), name)
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}", name
    return U.dumps(data), f"📁 Created **{c['name']}**.", ""


def coll_rename(store_json, view, name):
    try:
        data = U.rename_collection(U.loads(store_json), view, name)
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}", name
    return U.dumps(data), "✅ Renamed.", ""


def coll_delete(store_json, view):
    try:
        data = U.delete_collection(U.loads(store_json), view)
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}"
    return U.dumps(data), "🗑️ Collection deleted. Its bookmarks were moved to Favorites."


def bm_kind_toggle(kind):
    return gr.update(visible=kind == "quran"), gr.update(visible=kind == "hadith")


def bm_add(store_json, kind, surah, ayah, hadith_id, coll_id, note):
    try:
        ref = content.quran_ref(int(surah), int(ayah)) if kind == "quran" else hadith_id
    except (TypeError, ValueError):
        ref = None
    out, msg = _save_ref(store_json, ref, coll_id, note)
    return out, msg, ("" if out is not None and not isinstance(out, dict) else note)


def bm_select_note(store_json, bid):
    b = U.get_bookmark(U.loads(store_json), bid) if bid else None
    return b["note"] if b else gr.update()


def _bm_action(fn_name, store_json, bid, *args, ok):
    if not bid:
        return gr.update(), "Choose a bookmark from the list first."
    try:
        data = getattr(U, fn_name)(U.loads(store_json), bid, *args)
    except ValueError as ex:
        return gr.update(), f"⚠️ {ex}"
    return U.dumps(data), ok


def bm_update_note(store_json, bid, note):
    return _bm_action("set_bookmark_note", store_json, bid, note, ok="📝 Note updated.")


def bm_move(store_json, bid, to):
    return _bm_action("move_bookmark", store_json, bid, to, ok="📁 Moved.")


def bm_remove(store_json, bid):
    return _bm_action("remove_bookmark", store_json, bid, ok="🗑️ Bookmark removed.")


def bm_reflect(store_json, bid):
    b = U.get_bookmark(U.loads(store_json), bid) if bid else None
    if not b:
        return gr.update(), gr.update(), gr.update()
    return b["ref"], gr.Tabs(selected="journal"), ""


# ---------------------------------------------------------------------------- Stories
def _story_choices(group):
    return [(st["title"], st["id"]) for st in stories.by_group(group)]


def on_story_group(group):
    choices = _story_choices(group)
    first = choices[0][1] if choices else None
    return gr.update(choices=choices, value=first), (cards.story_html(stories.get(first)) if first else "")


def on_story_pick(story_id):
    st = stories.get(story_id)
    return cards.story_html(st) if st else gr.update()


def on_story_random(group):
    choices = _story_choices(group)
    if not choices:
        return gr.update(), gr.update()
    sid = random.choice(choices)[1]
    return gr.update(value=sid), cards.story_html(stories.get(sid))


def on_story_reflect(story_id):
    st = stories.get(story_id)
    ref = stories.first_ref(st) if st else None
    if not ref:
        return gr.update(), gr.update(), gr.update()
    return ref, gr.Tabs(selected="journal"), ""


# ---------------------------------------------------------------------------- Quiz
def quiz_stats_md(store_json):
    s = U.quiz_stats(U.loads(store_json))
    if not s["count"]:
        return "📊 No quizzes taken yet. Your scores are kept only in this browser."
    return f"📊 **{s['count']}** quizzes taken · best **{s['best_pct']}%** · last **{s['last_pct']}%**"


def _question_view(state):
    q, i, n = state["qs"][state["i"]], state["i"], len(state["qs"])
    return (f"Score so far: **{state['score']}** / {i}", cards.quiz_question_html(q, i, n),
            gr.update(choices=[(c, k) for k, c in enumerate(q["choices"])], value=None, interactive=True),
            "", gr.update(visible=True), gr.update(visible=False))


def quiz_start(category, length):
    qs = quiz.build_quiz(category, int(length))
    state = {"qs": qs, "i": 0, "score": 0, "wrong": [], "category": category, "answered": False}
    return (state, gr.update(visible=False), gr.update(visible=True), gr.update(visible=False), *_question_view(state))


def quiz_check(choice, state):
    if not state or state.get("answered"):
        return state, gr.update(), gr.update(), gr.update(), gr.update()
    if choice is None:
        return state, "⚠️ Please choose an answer first.", gr.update(), gr.update(), gr.update()
    q = state["qs"][state["i"]]
    ok, msg = quiz.check(q, int(choice))
    if ok:
        state["score"] += 1
    else:
        state["wrong"].append({"prompt": q["prompt"], "body": q["body"], "picked": q["choices"][int(choice)],
                               "correct": q["choices"][q["answer"]], "explanation": q["explanation"]})
    state["answered"] = True
    last = state["i"] == len(state["qs"]) - 1
    return (state, msg, gr.update(interactive=False), gr.update(visible=False),
            gr.update(visible=True, value="See my results ▶" if last else "Next question ▶"))


def quiz_next(state, store_json):
    """-> state, store, setup, play, results, result_md, review_html, then the 6 question-view components"""
    keep = (gr.update(),) * 6
    if not state or not state.get("answered"):
        return (state, gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), *keep)
    state["i"] += 1
    state["answered"] = False
    if state["i"] < len(state["qs"]):
        return (state, gr.update(), gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
                gr.update(), gr.update(), *_question_view(state))
    total = len(state["qs"])
    new_store = U.dumps(U.record_quiz(U.loads(store_json), state["category"], state["score"], total))
    return (state, new_store, gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
            f"### 🏁 {quiz.result_message(state['score'], total)}", cards.quiz_review_html(state["wrong"]), *keep)


def quiz_again():
    return gr.update(visible=True), gr.update(visible=False), gr.update(visible=False)


# ---------------------------------------------------------------------------- building the tabs
class Extras:
    def __init__(self, store_box):
        self.store = store_box
        self.md_box = gr.Textbox(visible=False)         # carries Markdown to the browser-side download
        self.j_edit_id = gr.Textbox(visible=False)

    # ---- Today
    def build_today(self):
        self.today_box = gr.Textbox(visible=False)
        self.day_box = gr.Textbox(visible=False)
        self.t_label = gr.Markdown()
        with gr.Row():
            self.t_prev = gr.Button("◀ Previous day")
            self.t_today = gr.Button("Today")
            self.t_next = gr.Button("Next day ▶")
        with gr.Row():
            self.t_coll = gr.Dropdown(choices=[("Favorites", U.FAVORITES_ID)], value=U.FAVORITES_ID,
                                      label="Save to collection", scale=2)
            self.t_status = gr.Markdown()
        self.t_ayah = gr.HTML()
        with gr.Row():
            self.t_save_a = gr.Button("⭐ Save this ayah")
            self.t_reflect_a = gr.Button("✍ Reflect on this ayah")
        self.t_hadith = gr.HTML()
        with gr.Row():
            self.t_save_h = gr.Button("⭐ Save this hadith")
            self.t_reflect_h = gr.Button("✍ Reflect on this hadith")
        self.t_prompt = gr.Markdown()
        gr.Markdown("Today's pair is chosen from DeenGuide's verified collection and is the same for everyone each day.")

    # ---- Read & Listen additions
    def build_reader_extras(self):
        with gr.Row():
            self.r_coll = gr.Dropdown(choices=[("Favorites", U.FAVORITES_ID)], value=U.FAVORITES_ID,
                                      label="Save verse to", scale=2)
            self.r_save = gr.Button("⭐ Save this verse", scale=2)
            self.r_reflect = gr.Button("✍ Reflect on this verse", scale=2)
        self.r_status = gr.Markdown()

    # ---- Stories
    def build_stories(self):
        gr.Markdown("Stories of the prophets and other Islamic narrations, told from the Quran and authentic hadith. "
                    "Each story shows a short summary and then the verses and hadith it is based on.")
        self.s_group = gr.Radio(choices=[("All", "all")] + [(g, g) for g in stories.GROUPS], value="all", label="Show")
        first = stories.by_group("all")[0]
        with gr.Row():
            self.s_pick = gr.Dropdown(choices=_story_choices("all"), value=first["id"], label="Story", scale=4)
            self.s_random = gr.Button("🎲 Surprise me", scale=1)
        self.s_html = gr.HTML(cards.story_html(first))
        self.s_reflect = gr.Button("✍ Reflect on this story")
        gr.Markdown("You can also ask about them in the Chat tab, for example “Tell me the story of Prophet Yusuf”.")

    # ---- Quiz
    def build_quiz(self):
        self.q_stats = gr.Markdown()
        with gr.Column() as self.q_setup:
            gr.Markdown("Test what you know. Verse, surah and hadith questions are generated from DeenGuide's verified "
                        "collection, so the answers are always checked against the sources.")
            self.q_cat = gr.Radio(choices=[(label, key) for key, label in quiz.CATEGORIES.items()], value="mixed", label="Topic")
            self.q_len = gr.Radio(choices=list(quiz.LENGTHS), value=10, label="Number of questions")
            self.q_start = gr.Button("Start quiz", variant="primary")
        with gr.Column(visible=False) as self.q_play:
            self.q_progress = gr.Markdown()
            self.q_html = gr.HTML()
            self.q_choice = gr.Radio(choices=[], label="Your answer", elem_id="dg-q-choice")
            self.q_check = gr.Button("Check answer", variant="primary")
            self.q_feedback = gr.Markdown()
            self.q_next = gr.Button("Next question ▶", visible=False)
        with gr.Column(visible=False) as self.q_results:
            self.q_result = gr.Markdown()
            self.q_review = gr.HTML()
            self.q_again = gr.Button("Play again", variant="primary")
        self.q_state = gr.State(None)

    # ---- Journal
    def build_journal(self):
        gr.Markdown("A private place for your reflections. **Your journal is saved only in this browser. The app does not "
                    "store it on the server** (it is only passed through to show and update it). Clearing your browser "
                    "data erases it, so download a backup now and then.")
        with gr.Row():
            with gr.Column(scale=3):
                self.j_text = gr.Textbox(label="Your reflection", lines=6, max_lines=14,
                                         placeholder="What is on your heart today?")
                with gr.Row():
                    self.j_mood = gr.Dropdown(choices=MOOD_CHOICES, value="reflective", label="How are you feeling?")
                    self.j_tags = gr.Textbox(label="Tags (optional)", placeholder="family, sabr, ramadan")
                self.j_ref = gr.Textbox(label="Attach a verse (optional)", placeholder="e.g. 2:153")
                self.j_ref_preview = gr.Markdown()
                with gr.Row():
                    self.j_save = gr.Button("Save entry", variant="primary")
                    self.j_new = gr.Button("New entry")
                    self.j_del = gr.Button("Delete this entry", variant="stop")
                self.j_status = gr.Markdown()
            with gr.Column(scale=1):
                self.j_prompt_btn = gr.Button("💡 Give me a prompt")
                self.j_prompt = gr.Markdown()
        gr.Markdown("### Your entries")
        with gr.Row():
            self.j_search = gr.Textbox(label="Search", placeholder="words or tags", scale=3)
            self.j_mood_f = gr.Dropdown(choices=[("All moods", "all")] + MOOD_CHOICES, value="all", label="Mood", scale=2)
            self.j_tag_f = gr.Dropdown(choices=["all"], value="all", label="Tag", scale=2)
        self.j_count = gr.Markdown()
        self.j_select = gr.Dropdown(choices=[], value=None, label="Open an entry to edit or delete it")
        self.j_html = gr.HTML()
        with gr.Accordion("Backup and restore", open=False):
            gr.Markdown("Downloads are created in your browser. Restoring **adds** what is missing and never overwrites "
                        "what you already have.")
            with gr.Row():
                self.j_export_md = gr.Button("Download journal (.md)")
                self.j_backup = gr.Button("Download full backup (.json)")
            self.j_restore_file = gr.File(label="Restore from a backup file", file_types=[".json"], type="filepath")
            self.j_restore = gr.Button("Restore")
            self.j_backup_status = gr.Markdown()

    # ---- Bookmarks
    def build_bookmarks(self):
        gr.Markdown("Save verses and hadith, organise them into collections, and add your own notes. "
                    "Saved only in this browser, not on the server.")
        with gr.Row():
            self.b_view = gr.Dropdown(choices=[("All bookmarks", "all")], value="all", label="Show collection", scale=3)
            self.b_new_name = gr.Textbox(label="Collection name", placeholder="e.g. Patience", scale=3)
            self.b_add_coll = gr.Button("＋ New collection", scale=2)
        with gr.Row():
            self.b_rename_btn = gr.Button("Rename shown collection to the name above")
            self.b_del_coll = gr.Button("Delete shown collection", variant="stop")
        with gr.Accordion("Add a bookmark", open=True):
            self.b_kind = gr.Radio(choices=[("Quran verse", "quran"), ("Hadith", "hadith")], value="quran", label="What to save")
            with gr.Row(visible=True) as self.b_quran_row:
                self.b_surah = gr.Dropdown(choices=reader.surah_choices(), value=2, label="Surah", scale=3)
                self.b_ayah = gr.Number(value=153, precision=0, minimum=1, label="Verse number", scale=1)
            self.b_hadith = gr.Dropdown(choices=HADITH_CHOICES, value=HADITH_CHOICES[0][1], label="Hadith", visible=False)
            with gr.Row():
                self.b_target = gr.Dropdown(choices=[("Favorites", U.FAVORITES_ID)], value=U.FAVORITES_ID,
                                            label="Save to collection", scale=2)
                self.b_note = gr.Textbox(label="Note (optional)", scale=3)
            self.b_add = gr.Button("⭐ Save bookmark", variant="primary")
        self.b_status = gr.Markdown()
        self.b_html = gr.HTML()
        with gr.Accordion("Manage a bookmark", open=False):
            self.b_select = gr.Dropdown(choices=[], value=None, label="Choose a bookmark")
            self.b_edit_note = gr.Textbox(label="Its note")
            with gr.Row():
                self.b_note_btn = gr.Button("Update note")
                self.b_move_to = gr.Dropdown(choices=[("Favorites", U.FAVORITES_ID)], value=U.FAVORITES_ID, label="Move to")
                self.b_move_btn = gr.Button("Move")
            with gr.Row():
                self.b_reflect = gr.Button("✍ Reflect on it")
                self.b_remove = gr.Button("Remove bookmark", variant="stop")

    # ---- all event wiring (after every tab exists)
    def wire(self, demo, tabs, surah_dd=None, verse_dd=None):
        s = self.store
        # storage: browser -> app on load, app -> browser on every change
        demo.load(on_store_load, s, s, js=LOAD_STORE_JS)
        s.change(None, s, None, js=PERSIST_JS)

        # Today
        today_out = [self.day_box, self.t_label, self.t_ayah, self.t_hadith, self.t_prompt]
        demo.load(on_today_load, self.today_box, [self.today_box, *today_out], js=LOCAL_DAY_JS)
        nav_in = [self.day_box, self.today_box]
        self.t_prev.click(on_today_nav(-1), nav_in, today_out)
        self.t_next.click(on_today_nav(+1), nav_in, today_out)
        self.t_today.click(on_today_nav(0), nav_in, today_out)
        self.t_save_a.click(on_today_save("ayah"), [s, self.day_box, self.t_coll], [s, self.t_status])
        self.t_save_h.click(on_today_save("hadith"), [s, self.day_box, self.t_coll], [s, self.t_status])
        reflect_out = [self.j_ref, tabs, self.j_edit_id]
        self.t_reflect_a.click(on_today_reflect("ayah"), self.day_box, reflect_out)
        self.t_reflect_h.click(on_today_reflect("hadith"), self.day_box, reflect_out)

        # Read & Listen
        if surah_dd is not None:
            self.r_save.click(on_reader_save, [s, surah_dd, verse_dd, self.r_coll], [s, self.r_status])
            self.r_reflect.click(on_reader_reflect, [surah_dd, verse_dd], reflect_out)

        # Journal
        self.j_ref.change(ref_preview, self.j_ref, self.j_ref_preview)
        editor = [self.j_edit_id, self.j_text, self.j_mood, self.j_tags, self.j_ref]
        self.j_save.click(journal_save, [s, self.j_edit_id, self.j_text, self.j_mood, self.j_tags, self.j_ref],
                          [s, self.j_status, *editor])
        self.j_select.input(journal_select, [s, self.j_select], [*editor, self.j_status])
        self.j_del.click(journal_delete, [s, self.j_edit_id], [s, self.j_status, *editor])
        self.j_new.click(journal_new, None, [*editor, self.j_status, self.j_select])
        self.j_prompt_btn.click(journal_prompt, None, self.j_prompt)
        jr_in, jr_out = [s, self.j_search, self.j_mood_f, self.j_tag_f], [self.j_html, self.j_select, self.j_tag_f, self.j_count]
        s.change(journal_refresh, jr_in, jr_out)
        for comp in (self.j_search, self.j_mood_f, self.j_tag_f):
            comp.input(journal_refresh, jr_in, jr_out)
        self.j_export_md.click(journal_export_md, s, [self.md_box, self.j_backup_status]).then(
            None, self.md_box, None, js=DOWNLOAD_MD_JS)
        self.j_backup.click(None, s, None, js=DOWNLOAD_BACKUP_JS)
        self.j_restore.click(restore_backup, [s, self.j_restore_file], [s, self.j_backup_status])

        # Bookmarks
        bm_in = [s, self.b_view, self.b_target, self.b_move_to, self.t_coll, self.r_coll]
        bm_out = [self.b_view, self.b_target, self.b_move_to, self.t_coll, self.r_coll, self.b_html, self.b_select]
        s.change(bookmarks_refresh, bm_in, bm_out)
        self.b_view.input(bookmarks_refresh, bm_in, bm_out)
        self.b_add_coll.click(coll_add, [s, self.b_new_name], [s, self.b_status, self.b_new_name])
        self.b_rename_btn.click(coll_rename, [s, self.b_view, self.b_new_name], [s, self.b_status, self.b_new_name])
        self.b_del_coll.click(coll_delete, [s, self.b_view], [s, self.b_status])
        self.b_kind.input(bm_kind_toggle, self.b_kind, [self.b_quran_row, self.b_hadith])
        self.b_add.click(bm_add, [s, self.b_kind, self.b_surah, self.b_ayah, self.b_hadith, self.b_target, self.b_note],
                         [s, self.b_status, self.b_note])
        self.b_select.input(bm_select_note, [s, self.b_select], self.b_edit_note)
        self.b_note_btn.click(bm_update_note, [s, self.b_select, self.b_edit_note], [s, self.b_status])
        self.b_move_btn.click(bm_move, [s, self.b_select, self.b_move_to], [s, self.b_status])
        self.b_remove.click(bm_remove, [s, self.b_select], [s, self.b_status])
        self.b_reflect.click(bm_reflect, [s, self.b_select], reflect_out)

        # Stories
        self.s_group.input(on_story_group, self.s_group, [self.s_pick, self.s_html])
        self.s_pick.input(on_story_pick, self.s_pick, self.s_html)
        self.s_random.click(on_story_random, self.s_group, [self.s_pick, self.s_html])
        self.s_reflect.click(on_story_reflect, self.s_pick, reflect_out)

        # Quiz
        view = [self.q_progress, self.q_html, self.q_choice, self.q_feedback, self.q_check, self.q_next]
        s.change(quiz_stats_md, s, self.q_stats)
        self.q_start.click(quiz_start, [self.q_cat, self.q_len], [self.q_state, self.q_setup, self.q_play, self.q_results, *view])
        self.q_check.click(quiz_check, [self.q_choice, self.q_state], [self.q_state, self.q_feedback, self.q_choice, self.q_check, self.q_next])
        self.q_next.click(quiz_next, [self.q_state, s],
                          [self.q_state, s, self.q_setup, self.q_play, self.q_results, self.q_result, self.q_review, *view])
        self.q_again.click(quiz_again, None, [self.q_setup, self.q_play, self.q_results])
