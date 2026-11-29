"""Read & Listen: full Quran text, per-verse audio, and a 'last read' bookmark.

Text: data/reader/quran_full.json (built by scripts/build_reader_data.py).
Audio: streamed by the user's browser from EveryAyah.com (verse-by-verse MP3, credited in the UI).
Bookmark: stored in the user's own browser (gr.BrowserState), so each person has their own."""
import html
import json
import math
from datetime import datetime, timezone
from functools import lru_cache

from . import config

PAGE_SIZE = 10
DATA_FILE = config.DATA_DIR / "reader" / "quran_full.json"

# key -> (display name, EveryAyah folder)
RECITERS = {
    "alafasy": ("Mishary Rashid Alafasy", "Alafasy_128kbps"),
    "husary": ("Mahmoud Khalil Al-Husary", "Husary_128kbps"),
    "abdulbasit": ("Abdul Basit (Murattal)", "Abdul_Basit_Murattal_192kbps"),
    "minshawy": ("Mohamed Siddiq Al-Minshawy (Murattal)", "Minshawy_Murattal_128kbps"),
    "sudais": ("Abdurrahman As-Sudais", "Abdurrahmaan_As-Sudais_192kbps"),
    "shuraym": ("Saood Ash-Shuraym", "Saood_ash-Shuraym_128kbps"),
}
DEFAULT_RECITER = "alafasy"
AUDIO_URL = "https://everyayah.com/data/{folder}/{s:03d}{a:03d}.mp3"
NO_BASMALA_HEADER = (1, 9)        # 1: basmala is verse 1 itself; 9: has none


# ----------------------------------------------------------------------------- data
@lru_cache(maxsize=1)
def load() -> dict:
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"{DATA_FILE} is missing. Copy it from the update, or run: python -m scripts.build_reader_data")
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for s in data["surahs"]:
        s["verses"] = [{"a": v[0], "ar": v[1], "en": v[2], "juz": v[3]} for v in s["verses"]]
    return data


def get_surah(n: int) -> dict:
    if not 1 <= int(n) <= 114:
        raise ValueError(f"surah must be 1-114, got {n}")
    return load()["surahs"][int(n) - 1]


def verse_count(n: int) -> int:
    return len(get_surah(n)["verses"])


def surah_choices() -> list[tuple[str, int]]:
    return [(f"{s['n']}. {s['name']} · {s['meaning']} ({len(s['verses'])} verses)", s["n"])
            for s in load()["surahs"]]


def page_count(n: int, size: int = PAGE_SIZE) -> int:
    return max(1, math.ceil(verse_count(n) / size))


def clamp_page(n: int, page, size: int = PAGE_SIZE) -> int:
    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    return min(max(page, 1), page_count(n, size))


def get_page(n: int, page, size: int = PAGE_SIZE) -> list[dict]:
    page = clamp_page(n, page, size)
    return get_surah(n)["verses"][(page - 1) * size: page * size]


def page_of_verse(ayah: int, size: int = PAGE_SIZE) -> int:
    return (int(ayah) - 1) // size + 1


def audio_url(reciter: str, surah: int, ayah: int) -> str:
    _, folder = RECITERS.get(reciter) or RECITERS[DEFAULT_RECITER]
    return AUDIO_URL.format(folder=folder, s=int(surah), a=int(ayah))


# ----------------------------------------------------------------------------- bookmark
def valid_bookmark(bm) -> dict | None:
    """Normalise whatever came back from the browser; anything corrupted or out of range -> None."""
    try:
        s, a = int(bm["surah"]), int(bm["ayah"])
        if not (1 <= s <= 114 and 1 <= a <= verse_count(s)):
            return None
        return {"surah": s, "ayah": a, "saved": str(bm.get("saved", ""))[:10]}
    except Exception:
        return None


def make_bookmark(surah, ayah, today: str | None = None) -> dict:
    bm = valid_bookmark({"surah": surah, "ayah": ayah, "saved": today or datetime.now(timezone.utc).date().isoformat()})
    if bm is None:
        raise ValueError(f"invalid verse {surah}:{ayah}")
    return bm


def bookmark_label(bm: dict) -> str:
    name = get_surah(bm["surah"])["name"]
    when = f", saved {bm['saved']}" if bm.get("saved") else ""
    return f"{name} {bm['surah']}:{bm['ayah']}{when}"


def banner_markdown(bm) -> str:
    bm = valid_bookmark(bm)
    if not bm:
        return ("📍 **No last-read mark yet.** Pick a verse below and press *Mark as last read*, "
                "and next time you can continue from there.")
    return f"📍 **Last read:** {bookmark_label(bm)} · saved in this browser."


# ----------------------------------------------------------------------------- rendering
def render_page_html(surah: int, page: int, reciter: str = DEFAULT_RECITER, show_en: bool = True,
                     bookmark=None, size: int = PAGE_SIZE) -> str:
    s = get_surah(surah)
    page = clamp_page(surah, page, size)
    pages = page_count(surah, size)
    verses = get_page(surah, page, size)
    bm = valid_bookmark(bookmark)
    urls = [audio_url(reciter, surah, v["a"]) for v in s["verses"]]     # whole surah: playback continues
    e = html.escape
    out = [f'<div class="dg-page" data-surah="{int(surah)}" data-urls="{e(json.dumps(urls), quote=True)}">',
           '<div class="dg-head">',
           f'<div class="dg-title">{s["n"]}. {e(s["name"])} <span class="dg-meta">· {e(s["meaning"])}</span></div>',
           f'<div class="dg-ar-title" dir="rtl" lang="ar">{e(s["arabic_name"])}</div>',
           f'<div class="dg-meta">{e(s["place"])} · {len(s["verses"])} verses · page {page} of {pages}</div>',
           f'<button class="dg-btn" onclick="dgPlayFrom(this,{verses[0]["a"]})">▶ Play from this page</button>',
           '</div>']
    if page == 1 and surah not in NO_BASMALA_HEADER:
        out.append(f'<div class="dg-basmala" dir="rtl" lang="ar">{e(load()["basmala"])}</div>')
    for v in verses:
        marked = bm is not None and bm["surah"] == surah and bm["ayah"] == v["a"]
        pin = '<span class="dg-pin">📍 Last read</span>' if marked else ""
        out.append(
            f'<div class="dg-ayah{" dg-mark" if marked else ""}" id="dg-ayah-{v["a"]}">'
            f'<div class="dg-row"><span class="dg-num">{surah}:{v["a"]}</span>'
            f'<button class="dg-play" title="Play from this verse" onclick="dgPlayFrom(this,{v["a"]})">▶</button>{pin}</div>'
            f'<div class="dg-ar" dir="rtl" lang="ar">{e(v["ar"])} <span class="dg-end">{v["a"]}</span></div>'
            + (f'<div class="dg-en">{e(v["en"])}</div>' if show_en else "") + '</div>')
    out.append("</div>")
    return "".join(out)


AUDIO_PLAYER_HTML = (
    '<div id="dg-player"><audio id="dg-audio" controls preload="none" style="width:100%" '
    'onended="dgNext()" onerror="dgAudioError()"></audio>'
    '<div id="dg-audio-msg" class="dg-meta">Press ▶ on a verse to listen. Playback continues to the end of the surah.</div></div>')

CREDITS_MARKDOWN = ("Arabic text: [Tanzil.net](https://tanzil.net) · Translation: Saheeh International · "
                    "Recitation audio: [EveryAyah.com](https://everyayah.com) (streamed from their server, internet needed). "
                    "This is a reading aid, not a replacement for a printed Mushaf or a teacher.")

HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Amiri&display=swap" rel="stylesheet">
<style>
.dg-page{max-width:920px;margin:0 auto}
.dg-head{text-align:center;margin:4px 0 10px}
.dg-title{font-size:1.25rem;font-weight:700}
.dg-ar-title{font-family:'Amiri','Scheherazade New','Noto Naskh Arabic','Traditional Arabic',serif;font-size:1.7rem;margin-top:2px}
.dg-meta{opacity:.7;font-size:.85rem;font-weight:400}
.dg-basmala{font-family:'Amiri','Scheherazade New','Noto Naskh Arabic','Traditional Arabic',serif;font-size:1.8rem;text-align:center;margin:10px 0 14px}
.dg-ayah{border:1px solid var(--border-color-primary,#444);border-radius:12px;padding:12px 16px;margin:10px 0;background:var(--block-background-fill,transparent)}
.dg-ayah.dg-playing{outline:2px solid #22c55e;background:rgba(34,197,94,.10)}
.dg-ayah.dg-mark{border-color:#f59e0b;box-shadow:inset 0 0 0 1px #f59e0b}
.dg-row{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.dg-num{font-size:.8rem;border:1px solid var(--border-color-primary,#666);border-radius:999px;padding:1px 10px;opacity:.9}
.dg-play,.dg-btn{cursor:pointer;border:1px solid var(--border-color-primary,#666);background:transparent;color:inherit;border-radius:999px;padding:2px 12px}
.dg-btn{margin-top:8px;padding:5px 16px}
.dg-play:hover,.dg-btn:hover{background:rgba(34,197,94,.18)}
.dg-pin{color:#f59e0b;font-size:.82rem;font-weight:600}
.dg-ar{font-family:'Amiri','Scheherazade New','Noto Naskh Arabic','Traditional Arabic',serif;font-size:1.9rem;line-height:2.4;text-align:right}
.dg-end{display:inline-block;font-family:sans-serif;font-size:.7rem;border:1px solid currentColor;border-radius:50%;min-width:1.7em;height:1.7em;line-height:1.7em;text-align:center;opacity:.7;vertical-align:middle}
.dg-en{opacity:.92;margin-top:6px;line-height:1.55}
</style>
<script>
window.dgMsg=function(t){var m=document.getElementById('dg-audio-msg');if(m){m.textContent=t;}};
window.dgHi=function(a){
  document.querySelectorAll('.dg-ayah').forEach(function(e){e.classList.remove('dg-playing');});
  var el=document.getElementById('dg-ayah-'+a);
  if(el){el.classList.add('dg-playing');el.scrollIntoView({behavior:'smooth',block:'center'});}
};
window.dgFollow=function(i){
  var a=i+1;
  if(document.getElementById('dg-ayah-'+a)){window.dgHi(a);return;}
  // moved past the last verse on screen: turn the page, but only if the previous verse was visible
  if(document.getElementById('dg-ayah-'+(a-1))){
    var nxt=document.getElementById('dg-next-btn');
    if(nxt){nxt.click();setTimeout(function(){window.dgHi(a);},900);}
  }
};
window.dgPlayAt=function(i){
  var au=document.getElementById('dg-audio');
  if(!au||!window.dgList||i<0||i>=window.dgList.length){return;}
  window.dgIdx=i;au.src=window.dgList[i];
  var p=au.play();if(p&&p.catch){p.catch(function(){window.dgMsg('Press play to start.');});}
  window.dgMsg('Playing '+window.dgSurah+':'+(i+1));
  window.dgFollow(i);
};
window.dgPlayFrom=function(btn,a){
  var box=btn.closest('.dg-page');if(!box){return;}
  try{window.dgList=JSON.parse(box.dataset.urls);}catch(e){return;}
  window.dgSurah=box.dataset.surah;window.dgPlayAt(a-1);
};
window.dgNext=function(){
  if(window.dgList&&window.dgIdx+1<window.dgList.length){window.dgPlayAt(window.dgIdx+1);}
  else{window.dgMsg('Finished the surah.');window.dgHi(-1);}
};
window.dgAudioError=function(){window.dgMsg('Could not load the audio. Check your internet connection, or try another reciter.');};
</script>
"""
