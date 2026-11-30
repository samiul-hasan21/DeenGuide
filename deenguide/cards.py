"""HTML for the Today, Journal, Bookmarks and Quiz tabs. Every piece of text is escaped."""
import html

from . import content, stories, userdata

e = html.escape

HEAD_EXTRA = """
<style>
.dg-card{border:1px solid var(--border-color-primary,#444);border-radius:14px;padding:14px 18px;margin:12px 0;background:var(--block-background-fill,transparent)}
.dg-cardhead{font-size:.8rem;letter-spacing:.04em;text-transform:uppercase;opacity:.7;margin-bottom:4px}
.dg-cardtitle{font-weight:700;margin:2px 0 6px}
.dg-card audio{width:100%;margin-top:8px}
.dg-card details{margin-top:8px;opacity:.95}
.dg-card summary{cursor:pointer;opacity:.8}
.dg-tag{display:inline-block;font-size:.75rem;border:1px solid var(--border-color-primary,#666);border-radius:999px;padding:0 9px;margin-right:6px;opacity:.85}
.dg-mood{font-size:.85rem;opacity:.9;margin-left:8px}
.dg-when{font-size:.8rem;opacity:.65}
.dg-note{margin-top:8px;padding:8px 12px;border-left:3px solid #f59e0b;background:rgba(245,158,11,.08);border-radius:6px}
.dg-entry{margin:8px 0;line-height:1.6}
.dg-empty{opacity:.7;text-align:center;padding:22px}
.dg-attached{margin-top:8px;padding:10px 14px;border-radius:10px;background:rgba(34,197,94,.07);border:1px solid rgba(34,197,94,.35)}
.dg-quiz-body{font-size:1.05rem;line-height:1.7;margin:8px 0}
.dg-src a{opacity:.8;font-size:.85rem}
</style>
<script>
window.dgDownload=function(name,text,type){
  try{
    var b=new Blob([text],{type:type||'text/plain'});var a=document.createElement('a');
    a.href=URL.createObjectURL(b);a.download=name;document.body.appendChild(a);a.click();
    setTimeout(function(){URL.revokeObjectURL(a.href);a.remove();},500);
  }catch(err){}
};
// only one recitation plays at a time (the reader's player included)
document.addEventListener('play',function(ev){
  document.querySelectorAll('audio').forEach(function(a){if(a!==ev.target){a.pause();}});
},true);
</script>
"""


def nl2br(text: str) -> str:
    return e(text).replace("\n", "<br>")


def reference_html(info: dict, audio: bool = True, open_arabic: bool = False) -> str:
    """A verse or hadith (from content.resolve_ref) as a block."""
    if info["type"] == "quran":
        parts = [f'<div class="dg-cardtitle">{e(info["title"])}</div>',
                 f'<div class="dg-ar" dir="rtl" lang="ar">{e(info["arabic"])}</div>',
                 f'<div class="dg-en">{e(info["en"])}</div>']
        if audio and info.get("audio"):
            parts.append(f'<audio controls preload="none" src="{e(info["audio"], quote=True)}"></audio>')
    else:
        parts = [f'<div class="dg-cardtitle">{e(info["title"])}'
                 + (f' <span class="dg-mood">{e(info["extra"])}</span>' if info.get("extra") else "") + "</div>",
                 f'<div class="dg-en">{nl2br(info["en"])}</div>']
        if info.get("arabic"):
            parts.append(f'<details{" open" if open_arabic else ""}><summary>Arabic text</summary>'
                         f'<div class="dg-ar" dir="rtl" lang="ar">{e(info["arabic"])}</div></details>')
        if info.get("url"):
            parts.append(f'<div class="dg-src"><a href="{e(info["url"], quote=True)}" target="_blank" '
                         f'rel="noopener noreferrer">View on sunnah.com ↗</a></div>')
    return "".join(parts)


def daily_card(heading: str, info: dict) -> str:
    return f'<div class="dg-card"><div class="dg-cardhead">{e(heading)}</div>{reference_html(info)}</div>'


def journal_list_html(entries: list[dict], resolve) -> str:
    if not entries:
        return '<div class="dg-empty">No entries yet. Write your first reflection above. 🌿</div>'
    out = []
    for en in entries:
        tags = "".join(f'<span class="dg-tag">#{e(t)}</span>' for t in en["tags"])
        att = ""
        info = resolve(en["ref"]) if en.get("ref") else None
        if info:
            att = f'<div class="dg-attached">{reference_html(info, audio=False)}</div>'
        out.append(
            f'<div class="dg-card"><div><span class="dg-when">{e(en["created"][:10])}</span>'
            f'<span class="dg-mood">{e(userdata.MOODS.get(en["mood"], ""))}</span></div>'
            f'<div class="dg-entry">{nl2br(en["text"])}</div>{att}<div style="margin-top:8px">{tags}</div></div>')
    return "".join(out)


def bookmarks_list_html(bookmarks: list[dict], collections: dict, resolve) -> str:
    if not bookmarks:
        return '<div class="dg-empty">Nothing saved here yet. Use ⭐ on a verse or hadith, or add one above.</div>'
    out = []
    for b in bookmarks:
        info = resolve(b["ref"])
        if not info:
            continue
        note = f'<div class="dg-note">📝 {nl2br(b["note"])}</div>' if b["note"] else ""
        out.append(f'<div class="dg-card"><div class="dg-cardhead">📁 {e(collections.get(b["collection"], "Favorites"))}'
                   f' · saved {e(b["created"][:10])}</div>{reference_html(info)}{note}</div>')
    return "".join(out) or '<div class="dg-empty">Nothing saved here yet.</div>'


def quiz_question_html(q: dict, index: int, total: int) -> str:
    parts = [f'<div class="dg-cardhead">Question {index + 1} of {total}</div>',
             f'<div class="dg-cardtitle">{e(q["prompt"])}</div>']
    if q.get("arabic"):
        parts.append(f'<div class="dg-ar" dir="rtl" lang="ar">{e(q["arabic"])}</div>')
    if q.get("body"):
        parts.append(f'<div class="dg-quiz-body">{nl2br(q["body"])}</div>')
    return f'<div class="dg-card">{"".join(parts)}</div>'


def quiz_review_html(wrong: list[dict]) -> str:
    if not wrong:
        return '<div class="dg-card">🎉 You answered everything correctly.</div>'
    out = ['<div class="dg-card"><div class="dg-cardhead">Review: what to look at again</div>']
    for w in wrong:
        out.append(f'<div class="dg-entry"><b>{e(w["prompt"])}</b>'
                   + (f'<br><span class="dg-when">{e(w["body"][:160])}</span>' if w.get("body") else "")
                   + f'<br>Your answer: {e(w["picked"])} · Correct: <b>{e(w["correct"])}</b><br>{e(w["explanation"])}</div>')
    out.append("</div>")
    return "".join(out)


def story_html(story: dict) -> str:
    """A whole story: summary (clearly labelled), then every passage and hadith it is based on."""
    tags = "".join(f'<span class="dg-tag">{e(t)}</span>' for t in story["themes"])
    out = [f'<div class="dg-card"><div class="dg-cardhead">{e(story["group"])}</div>'
           f'<div class="dg-cardtitle">{e(story["title"])}</div><div>{tags}</div>'
           f'<div class="dg-note"><b>Summary</b>, written for DeenGuide from the sources below. '
           f'The verses and hadith are the sources.<br>{e(story["summary"])}</div></div>']
    for i, p in enumerate(story["passages"]):
        s_, a, b = stories.parse_range(p["quran"])
        label = f"Quran {s_}:{a}" + (f"–{b}" if b != a else "")
        verses = "".join(
            f'<div class="dg-ayah"><div class="dg-row"><span class="dg-num">{v["surah"]}:{v["a"]}</span></div>'
            f'<div class="dg-ar" dir="rtl" lang="ar">{e(v["ar"])}</div><div class="dg-en">{e(v["en"])}</div></div>'
            for v in stories.passage_verses(p))
        out.append(f'<div class="dg-card"><details{" open" if i == 0 else ""}><summary><b>{e(p["title"])}</b> · '
                   f'{e(label)}</summary>{verses}</details></div>')
    for hid in story["hadith"]:
        info = content.resolve_ref(hid)
        if info:
            out.append(f'<div class="dg-card"><details><summary><b>Hadith</b> · {e(info["title"])}</summary>'
                       f'{reference_html(info, audio=False)}</details></div>')
    return "".join(out)
