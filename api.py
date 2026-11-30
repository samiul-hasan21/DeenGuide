"""JSON API + the mobile frontend.  Run:  uvicorn api:app --host 0.0.0.0 --port 8000
Put this file next to app.py (project root) and the frontend/ folder beside it."""
import uuid  # noqa: F401
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from deenguide import config, content, daily, quiz, reader
from deenguide.filters import normalize_filters
from deenguide.graph import build_chat_graph
from deenguide.persistence import sqlite_checkpointer

app = FastAPI(title="DeenGuide API")
_graph = None


def graph():
    global _graph
    if _graph is None:
        _graph = build_chat_graph(sqlite_checkpointer(config.CHAT_DB))
    return _graph


class ChatIn(BaseModel):
    question: str
    thread_id: str
    sources: list[str] | None = None


@app.post("/api/chat")
def chat(b: ChatIn):
    q = b.question.strip()
    if not q or len(q) > 1000:
        raise HTTPException(400, "Please type a question (up to 1000 characters).")
    cfg = {"configurable": {"thread_id": b.thread_id[:64]}, "run_name": "deenguide_api", "tags": ["api"]}
    try:
        out = graph().invoke({"question": q, "messages": [HumanMessage(q)],
                              "filters": normalize_filters({"sources": b.sources})}, cfg)
    except Exception:
        raise HTTPException(503, "The assistant is unavailable right now. Please try again.")
    return {"text": out["final_text"]}


@app.get("/api/daily")
def api_daily(day: str = ""):
    d = daily.parse_day(day)
    return {"label": daily.day_label(d), "prompt": daily.reflection_prompt(d),
            "ayah": content.resolve_ref(daily.daily_ayah(d)["ref"]),
            "hadith": content.resolve_ref(daily.daily_hadith(d)["id"])}


@app.get("/api/surahs")
def surahs():
    return [{"n": s["n"], "name": s["name"], "meaning": s["meaning"]} for s in reader.load()["surahs"]]


@app.get("/api/surah/{n}")
def surah(n: int, reciter: str = reader.DEFAULT_RECITER):
    if not 1 <= n <= 114:
        raise HTTPException(404, "No such surah.")
    s = reader.get_surah(n)
    return {"n": n, "basmala": "" if n in reader.NO_BASMALA_HEADER else reader.load()["basmala"],
            "verses": [{"a": v["a"], "ar": v["ar"], "en": v["en"], "audio": reader.audio_url(reciter, n, v["a"])}
                       for v in s["verses"]]}


@app.get("/api/quiz")
def api_quiz(category: str = "mixed", n: int = 10):
    return quiz.build_quiz(category, min(max(n, 1), 15))


app.mount("/", StaticFiles(directory=config.ROOT / "frontend", html=True), name="web")
