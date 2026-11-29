"""A person's own data: journal, bookmarks, collections, quiz history.

Everything is ONE plain dict (serialised to JSON) that lives in the person's own browser
(localStorage), never on the server. All functions are pure: they take the dict and return a new one.
`loads` is deliberately forgiving, so a damaged or hand-edited backup can never crash the app."""
import json
import re
import uuid
from copy import deepcopy
from datetime import datetime, timezone

from . import content

VERSION = 1
FAVORITES_ID = "favorites"
MOODS = {
    "grateful": "😊 Grateful", "peaceful": "😌 Peaceful", "hopeful": "🌱 Hopeful",
    "reflective": "🤔 Reflective", "anxious": "😟 Anxious", "sad": "😢 Sad",
    "struggling": "😞 Struggling", "angry": "😠 Angry", "other": "📝 Other",
}
MAX_ENTRIES, MAX_TEXT, MAX_TAGS, MAX_TAG_LEN = 2000, 8000, 8, 24
MAX_BOOKMARKS, MAX_COLLECTIONS, MAX_NAME, MAX_NOTE, MAX_QUIZ = 2000, 50, 40, 500, 30


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def empty() -> dict:
    return {"v": VERSION, "journal": [], "collections": [{"id": FAVORITES_ID, "name": "Favorites", "created": ""}],
            "bookmarks": [], "quiz": []}


# ------------------------------------------------------------------ cleaning (forgiving load)
def parse_tags(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [str(x) for x in value]
    else:
        parts = re.split(r"[,;\n]+", str(value or "").replace("#", ","))
    out = []
    for p in parts:
        t = re.sub(r"[^\w\-]+", "", re.sub(r"\s+", "-", p.strip().lower()), flags=re.UNICODE)[:MAX_TAG_LEN]
        if t and t not in out:
            out.append(t)
    return out[:MAX_TAGS]


def _s(v, limit) -> str:
    return v.strip()[:limit] if isinstance(v, str) else ""


def _clean_journal(items) -> list[dict]:
    out, seen = [], set()
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        text = _s(it.get("text"), MAX_TEXT)
        if not text:
            continue
        eid = _s(it.get("id"), 40) or _id("j")
        if eid in seen:
            continue
        seen.add(eid)
        mood = it.get("mood") if it.get("mood") in MOODS else "other"
        out.append({"id": eid, "text": text, "mood": mood, "tags": parse_tags(it.get("tags")),
                    "ref": content.parse_ref(it.get("ref")), "created": _s(it.get("created"), 40) or _now(),
                    "updated": _s(it.get("updated"), 40) or _s(it.get("created"), 40) or _now()})
    out.sort(key=lambda e: (e["created"], e["id"]), reverse=True)
    return out[:MAX_ENTRIES]


def _clean_collections(items) -> list[dict]:
    out = [{"id": FAVORITES_ID, "name": "Favorites", "created": ""}]
    names, ids = {"favorites"}, {FAVORITES_ID}
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        cid, name = _s(it.get("id"), 40), _s(it.get("name"), MAX_NAME)
        if not cid or not name or cid in ids or name.lower() in names:
            continue
        ids.add(cid); names.add(name.lower())
        out.append({"id": cid, "name": name, "created": _s(it.get("created"), 40)})
    return out[:MAX_COLLECTIONS]


def _clean_bookmarks(items, coll_ids) -> list[dict]:
    out, ids, pairs = [], set(), set()
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        ref = content.parse_ref(it.get("ref"))
        if not ref:
            continue
        cid = it.get("collection") if it.get("collection") in coll_ids else FAVORITES_ID
        bid = _s(it.get("id"), 40) or _id("b")
        if bid in ids or (ref, cid) in pairs:
            continue
        ids.add(bid); pairs.add((ref, cid))
        out.append({"id": bid, "ref": ref, "collection": cid, "note": _s(it.get("note"), MAX_NOTE),
                    "created": _s(it.get("created"), 40) or _now()})
    return out[:MAX_BOOKMARKS]


def _clean_quiz(items) -> list[dict]:
    out = []
    for it in items if isinstance(items, list) else []:
        try:
            score, total = int(it["score"]), int(it["total"])
            cat = _s(it.get("category"), 20)
            if cat and total > 0 and 0 <= score <= total:
                out.append({"date": _s(it.get("date"), 40), "category": cat, "score": score, "total": total})
        except Exception:
            continue
    return out[-MAX_QUIZ:]


def loads(raw) -> dict:
    """Never raises: anything unreadable becomes a fresh empty store."""
    data = empty()
    try:
        obj = json.loads(raw) if isinstance(raw, (str, bytes)) and raw else None
    except Exception:
        obj = None
    if not isinstance(obj, dict):
        return data
    data["journal"] = _clean_journal(obj.get("journal"))
    data["collections"] = _clean_collections(obj.get("collections"))
    data["bookmarks"] = _clean_bookmarks(obj.get("bookmarks"), {c["id"] for c in data["collections"]})
    data["quiz"] = _clean_quiz(obj.get("quiz"))
    return data


def dumps(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


# ------------------------------------------------------------------ journal
def _check_ref(ref) -> str | None:
    if ref is None or (isinstance(ref, str) and not ref.strip()):
        return None
    parsed = content.parse_ref(ref)
    if not parsed:
        raise ValueError("That verse or hadith was not found. Use a verse like 2:153.")
    return parsed


def _check_text(text) -> str:
    text = (text or "").strip()
    if not text:
        raise ValueError("Please write something first.")
    if len(text) > MAX_TEXT:
        raise ValueError(f"That is too long (the limit is {MAX_TEXT} characters per entry).")
    return text


def add_entry(data, text, mood="other", tags="", ref=None, now=None):
    text, ref = _check_text(text), _check_ref(ref)
    if len(data["journal"]) >= MAX_ENTRIES:
        raise ValueError("Your journal is full. Please export a backup and delete some entries.")
    data = deepcopy(data)
    now = now or _now()
    entry = {"id": _id("j"), "text": text, "mood": mood if mood in MOODS else "other", "tags": parse_tags(tags),
             "ref": ref, "created": now, "updated": now}
    data["journal"].insert(0, entry)
    return data, entry


def get_entry(data, entry_id):
    return next((e for e in data["journal"] if e["id"] == entry_id), None)


def update_entry(data, entry_id, text, mood="other", tags="", ref=None, now=None):
    if not get_entry(data, entry_id):
        raise ValueError("That entry no longer exists.")
    text, ref = _check_text(text), _check_ref(ref)
    data = deepcopy(data)
    e = get_entry(data, entry_id)
    e.update(text=text, mood=mood if mood in MOODS else "other", tags=parse_tags(tags), ref=ref,
             updated=now or _now())
    return data, e


def delete_entry(data, entry_id):
    if not get_entry(data, entry_id):
        raise ValueError("That entry no longer exists.")
    data = deepcopy(data)
    data["journal"] = [e for e in data["journal"] if e["id"] != entry_id]
    return data


def search_entries(data, query="", mood=None, tag=None) -> list[dict]:
    q = (query or "").strip().lower()
    out = []
    for e in data["journal"]:
        if mood and mood != "all" and e["mood"] != mood:
            continue
        if tag and tag != "all" and tag not in e["tags"]:
            continue
        if q and q not in e["text"].lower() and not any(q in t for t in e["tags"]):
            continue
        out.append(e)
    return out


def all_tags(data) -> list[str]:
    return sorted({t for e in data["journal"] for t in e["tags"]})


def journal_markdown(data, entries=None) -> str:
    entries = data["journal"] if entries is None else entries
    if not entries:
        return ""
    lines = ["# My DeenGuide Journal", "", f"*Exported {_now()[:10]}. {len(entries)} entries.*", ""]
    for e in entries:
        lines += [f"## {e['created'][:10]} · {MOODS[e['mood']]}", ""]
        if e["tags"]:
            lines += ["Tags: " + " ".join(f"#{t}" for t in e["tags"]), ""]
        info = content.resolve_ref(e["ref"]) if e["ref"] else None
        if info:
            lines += [f"> **{info['title']}**", f"> {info['arabic']}", f"> {info['en']}", ""]
        lines += [e["text"], ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ collections and bookmarks
def _name(name) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("Please type a name.")
    return name[:MAX_NAME]


def _name_taken(data, name, except_id=None) -> bool:
    return any(c["name"].lower() == name.lower() and c["id"] != except_id for c in data["collections"])


def add_collection(data, name):
    name = _name(name)
    if _name_taken(data, name):
        raise ValueError(f"You already have a collection called “{name}”.")
    if len(data["collections"]) >= MAX_COLLECTIONS:
        raise ValueError("You have reached the maximum number of collections.")
    data = deepcopy(data)
    coll = {"id": _id("c"), "name": name, "created": _now()}
    data["collections"].append(coll)
    return data, coll


def get_collection(data, cid):
    return next((c for c in data["collections"] if c["id"] == cid), None)


def rename_collection(data, cid, name):
    if cid == FAVORITES_ID:
        raise ValueError("“Favorites” is the default collection and cannot be renamed.")
    if not get_collection(data, cid):
        raise ValueError("That collection no longer exists.")
    name = _name(name)
    if _name_taken(data, name, except_id=cid):
        raise ValueError(f"You already have a collection called “{name}”.")
    data = deepcopy(data)
    get_collection(data, cid)["name"] = name
    return data


def delete_collection(data, cid):
    """Bookmarks inside are NOT lost: they move to Favorites."""
    if cid == FAVORITES_ID:
        raise ValueError("“Favorites” is the default collection and cannot be deleted.")
    if not get_collection(data, cid):
        raise ValueError("That collection no longer exists.")
    data = deepcopy(data)
    have = {b["ref"] for b in data["bookmarks"] if b["collection"] == FAVORITES_ID}
    kept = []
    for b in data["bookmarks"]:
        if b["collection"] == cid:
            if b["ref"] in have:
                continue                      # already saved in Favorites: drop the duplicate
            b["collection"] = FAVORITES_ID
            have.add(b["ref"])
        kept.append(b)
    data["bookmarks"] = kept
    data["collections"] = [c for c in data["collections"] if c["id"] != cid]
    return data


def get_bookmark(data, bid):
    return next((b for b in data["bookmarks"] if b["id"] == bid), None)


def add_bookmark(data, ref, collection_id=FAVORITES_ID, note="", now=None):
    """Returns (data, bookmark, created). Saving the same verse to the same collection again updates its note."""
    canon = content.parse_ref(ref)
    if not canon:
        raise ValueError("That verse or hadith was not found. Use a verse like 2:153.")
    if not get_collection(data, collection_id):
        raise ValueError("That collection no longer exists.")
    note = _s(note, MAX_NOTE)
    existing = next((b for b in data["bookmarks"] if b["ref"] == canon and b["collection"] == collection_id), None)
    data = deepcopy(data)
    if existing:
        b = get_bookmark(data, existing["id"])
        if note:
            b["note"] = note
        return data, b, False
    if len(data["bookmarks"]) >= MAX_BOOKMARKS:
        raise ValueError("You have reached the maximum number of bookmarks.")
    b = {"id": _id("b"), "ref": canon, "collection": collection_id, "note": note, "created": now or _now()}
    data["bookmarks"].insert(0, b)
    return data, b, True


def remove_bookmark(data, bid):
    if not get_bookmark(data, bid):
        raise ValueError("That bookmark no longer exists.")
    data = deepcopy(data)
    data["bookmarks"] = [b for b in data["bookmarks"] if b["id"] != bid]
    return data


def set_bookmark_note(data, bid, note):
    if not get_bookmark(data, bid):
        raise ValueError("That bookmark no longer exists.")
    data = deepcopy(data)
    get_bookmark(data, bid)["note"] = _s(note, MAX_NOTE)
    return data


def move_bookmark(data, bid, cid):
    b = get_bookmark(data, bid)
    if not b:
        raise ValueError("That bookmark no longer exists.")
    if not get_collection(data, cid):
        raise ValueError("That collection no longer exists.")
    data = deepcopy(data)
    if any(x["ref"] == b["ref"] and x["collection"] == cid and x["id"] != bid for x in data["bookmarks"]):
        data["bookmarks"] = [x for x in data["bookmarks"] if x["id"] != bid]    # already there: just merge
    else:
        get_bookmark(data, bid)["collection"] = cid
    return data


def bookmarks_in(data, cid=None) -> list[dict]:
    return [b for b in data["bookmarks"] if not cid or cid == "all" or b["collection"] == cid]


# ------------------------------------------------------------------ quiz history
def record_quiz(data, category, score, total, now=None):
    if total <= 0 or not 0 <= score <= total:
        raise ValueError("invalid score")
    data = deepcopy(data)
    data["quiz"].append({"date": (now or _now())[:10], "category": category, "score": int(score), "total": int(total)})
    data["quiz"] = data["quiz"][-MAX_QUIZ:]
    return data


def quiz_stats(data) -> dict:
    qs = data["quiz"]
    if not qs:
        return {"count": 0, "best_pct": 0, "last_pct": 0, "by_category": {}}
    pct = lambda q: round(100 * q["score"] / q["total"])
    by = {}
    for q in qs:
        by[q["category"]] = max(by.get(q["category"], 0), pct(q))
    return {"count": len(qs), "best_pct": max(pct(q) for q in qs), "last_pct": pct(qs[-1]), "by_category": by}


# ------------------------------------------------------------------ backup / restore
def strict_loads(raw) -> dict:
    """For importing a backup: unlike loads(), refuse things that are not a DeenGuide backup."""
    try:
        obj = json.loads(raw)
    except Exception:
        raise ValueError("That file is not a valid DeenGuide backup.")
    if not isinstance(obj, dict) or "v" not in obj or not any(k in obj for k in ("journal", "bookmarks", "collections")):
        raise ValueError("That file is not a valid DeenGuide backup.")
    return loads(raw)


def merge(data, other) -> tuple[dict, dict]:
    """Add everything from `other` that is not already in `data`. Returns (merged, counts)."""
    data = deepcopy(data)
    counts = {"journal": 0, "bookmarks": 0, "collections": 0}
    have_j = {e["id"]: e for e in data["journal"]}
    for e in other["journal"]:
        mine = have_j.get(e["id"])
        if mine is None:
            data["journal"].append(deepcopy(e)); counts["journal"] += 1
        elif e["updated"] > mine["updated"]:
            mine.update(deepcopy(e))
    data["journal"].sort(key=lambda e: (e["created"], e["id"]), reverse=True)
    data["journal"] = data["journal"][:MAX_ENTRIES]
    cmap = {FAVORITES_ID: FAVORITES_ID}
    for c in other["collections"]:
        if c["id"] == FAVORITES_ID:
            continue
        same_id = get_collection(data, c["id"])
        same_name = next((x for x in data["collections"] if x["name"].lower() == c["name"].lower()), None)
        if same_id or same_name:
            cmap[c["id"]] = (same_id or same_name)["id"]
        elif len(data["collections"]) < MAX_COLLECTIONS:
            data["collections"].append(deepcopy(c)); cmap[c["id"]] = c["id"]; counts["collections"] += 1
    have_b = {(b["ref"], b["collection"]) for b in data["bookmarks"]}
    for b in other["bookmarks"]:
        cid = cmap.get(b["collection"], FAVORITES_ID)
        if (b["ref"], cid) in have_b or len(data["bookmarks"]) >= MAX_BOOKMARKS:
            continue
        nb = deepcopy(b); nb["collection"] = cid
        if any(x["id"] == nb["id"] for x in data["bookmarks"]):
            nb["id"] = _id("b")
        data["bookmarks"].append(nb); have_b.add((b["ref"], cid)); counts["bookmarks"] += 1
    seen = {(q["date"], q["category"], q["score"], q["total"]) for q in data["quiz"]}
    for q in other["quiz"]:
        if (q["date"], q["category"], q["score"], q["total"]) not in seen:
            data["quiz"].append(deepcopy(q))
    data["quiz"] = sorted(data["quiz"], key=lambda q: q["date"])[-MAX_QUIZ:]
    return data, counts
