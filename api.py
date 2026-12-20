"""JSON API + the mobile frontend.

Local:       uvicorn api:app --host 0.0.0.0 --port 8000
Production:  see Dockerfile / DEPLOY.md  (runs behind an HTTPS proxy, so --proxy-headers is on)

Settings come from environment variables (all optional):
  CORS_ORIGINS        comma-separated allowed origins, default "*"  (no cookies are used, so "*" is safe)
  CHAT_PER_MINUTE     per-IP limit for /api/chat            (default 6)
  CHAT_PER_DAY        per-IP limit for /api/chat per 24 h   (default 60)
  CHAT_GLOBAL_PER_DAY hard cap on /api/chat for ALL users   (default 3000)  <- your cost ceiling
  API_PER_MINUTE      per-IP limit for every other /api/*   (default 120)
  CLIENT_IP_HEADER    comma-separated headers that carry the visitor's IP, checked in order
                      (default "x-forwarded-for"; on Render use "cf-connecting-ip,x-forwarded-for")
  ENABLE_DOCS         set to 1 to expose /docs
  WARMUP              set to 0 to skip loading the models at start-up
"""
import ipaddress
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from deenguide import config, content, daily, quiz, reader, stories
from deenguide.filters import normalize_filters
from deenguide.graph import build_chat_graph
from deenguide.llm import ModelConfigError
from deenguide.persistence import sqlite_checkpointer

log = logging.getLogger("deenguide.api")


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, default)))
    except ValueError:
        return default


CHAT_PER_MINUTE = _int_env("CHAT_PER_MINUTE", 6)
CHAT_PER_DAY = _int_env("CHAT_PER_DAY", 60)
CHAT_GLOBAL_PER_DAY = _int_env("CHAT_GLOBAL_PER_DAY", 3000)
API_PER_MINUTE = _int_env("API_PER_MINUTE", 120)
DAY, MINUTE = 86400, 60


# ----------------------------------------------------------------------------- rate limiting
class RateLimiter:
    """In-memory sliding-window limiter. Fine for ONE server process (which is what this app runs as:
    SQLite + Chroma live on one disk). If you ever scale to several instances, move this to Redis."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
        self._calls = 0

    def check(self, rules: list[tuple[str, int, int]]) -> int:
        """rules = [(key, limit, window_seconds)]. All must pass, then all are recorded.
        Returns 0 if allowed, otherwise the seconds to wait."""
        now = time.monotonic()
        with self._lock:
            self._calls += 1
            if self._calls % 500 == 0:
                self._sweep(now)
            wait = 0
            for key, limit, window in rules:
                q = self._hits[key]
                while q and now - q[0] >= window:
                    q.popleft()
                if len(q) >= limit:
                    wait = max(wait, int(window - (now - q[0])) + 1)
            if wait:
                return wait
            for key, _, _ in rules:
                self._hits[key].append(now)
            return 0

    def _sweep(self, now: float) -> None:
        for k in [k for k, q in self._hits.items() if not q or now - q[-1] >= DAY]:
            del self._hits[k]


limiter = RateLimiter()


CLIENT_IP_HEADERS = [h.strip().lower() for h in os.getenv("CLIENT_IP_HEADER", "x-forwarded-for").split(",")
                     if h.strip()]


def _client_ip(request: Request) -> str:
    """The visitor's IP. Behind a host's HTTPS proxy request.client is the PROXY, so read the forwarding header.
    Only list headers your host really sets itself: anyone can send a fake one. Per-IP limits are therefore
    best-effort; CHAT_GLOBAL_PER_DAY is the hard ceiling on cost."""
    for name in CLIENT_IP_HEADERS:
        value = request.headers.get(name, "").split(",")[0].strip()
        try:
            return str(ipaddress.ip_address(value))        # ignore anything that is not a real IP address
        except ValueError:
            continue
    return request.client.host if request.client else "unknown"


def _reject(wait: int, what: str):
    raise HTTPException(429, f"Too many {what}. Please try again in {wait} seconds." if wait < 120
                        else f"Too many {what}. Please try again later.",
                        headers={"Retry-After": str(wait)})


def limit_api(request: Request):
    ip = _client_ip(request)
    wait = limiter.check([(f"api:{ip}", API_PER_MINUTE, MINUTE)])
    if wait:
        _reject(wait, "requests")


def limit_chat(request: Request):
    ip = _client_ip(request)
    wait = limiter.check([(f"chat-min:{ip}", CHAT_PER_MINUTE, MINUTE),
                          (f"chat-day:{ip}", CHAT_PER_DAY, DAY),
                          ("chat-global", CHAT_GLOBAL_PER_DAY, DAY)])
    if wait:
        _reject(wait, "questions")


# ----------------------------------------------------------------------------- app
_graph = None
_graph_lock = threading.Lock()


def graph():
    global _graph
    if _graph is None:
        with _graph_lock:
            if _graph is None:
                _graph = build_chat_graph(sqlite_checkpointer(config.CHAT_DB))
    return _graph


def _warm_up():
    """Load the chat graph and the embedding model once, so the first real question isn't slow."""
    try:
        graph()
        from deenguide.vectorstore import embeddings
        embeddings()
        log.info("warm-up done")
    except Exception:
        log.exception("warm-up failed (the API still starts; the error will repeat on the first chat)")


@asynccontextmanager
async def lifespan(_app):
    if os.getenv("WARMUP", "1") == "1":
        threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(title="DeenGuide API", lifespan=lifespan,
              docs_url="/docs" if os.getenv("ENABLE_DOCS") == "1" else None,
              redoc_url=None, openapi_url="/openapi.json" if os.getenv("ENABLE_DOCS") == "1" else None)

_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["Content-Type"], allow_credentials=False, max_age=3600)
app.add_middleware(GZipMiddleware, minimum_size=1000)      # the surah JSON compresses ~5x: matters on mobile data


class ChatIn(BaseModel):
    question: str
    thread_id: str
    sources: list[str] | None = None
    transparency: bool = False        # True -> append the long "How this answer was found" block to `text`


@app.get("/healthz")
def healthz():
    """Liveness check for the host (does not call any model)."""
    return {"ok": True}


@app.post("/api/chat", dependencies=[Depends(limit_chat)])
def chat(b: ChatIn):
    q = b.question.strip()
    if not q or len(q) > 1000:
        raise HTTPException(400, "Please type a question (up to 1000 characters).")
    tid = re.sub(r"[^A-Za-z0-9_-]", "", b.thread_id)[:64]
    if not tid:
        raise HTTPException(400, "Missing conversation id.")
    cfg = {"configurable": {"thread_id": tid}, "run_name": "deenguide_api", "tags": ["api"]}
    try:
        out = graph().invoke({"question": q, "messages": [HumanMessage(q)],
                              "filters": normalize_filters({"sources": b.sources}),
                              "transparency": b.transparency}, cfg)
    except ModelConfigError:
        log.exception("no language model is configured")      # the details stay in the server log, not the response
        raise HTTPException(503, "The assistant is not set up on the server yet.")
    except Exception:
        log.exception("chat failed")
        raise HTTPException(503, "The assistant is unavailable right now. Please try again.")
    return {"text": out["final_text"], "suggestions": out.get("suggestions") or [],
            "confidence": out.get("confidence") or None}


@app.get("/api/daily", dependencies=[Depends(limit_api)])
def api_daily(day: str = ""):
    d = daily.parse_day(day)
    return {"label": daily.day_label(d), "prompt": daily.reflection_prompt(d),
            "ayah": content.resolve_ref(daily.daily_ayah(d)["ref"]),
            "hadith": content.resolve_ref(daily.daily_hadith(d)["id"])}


def _reciter(key: str) -> str:
    return key if key in reader.RECITERS else reader.DEFAULT_RECITER


@app.get("/api/surahs", dependencies=[Depends(limit_api)])
def surahs():
    return [{"n": s["n"], "name": s["name"], "meaning": s["meaning"]} for s in reader.load()["surahs"]]


@app.get("/api/surah/{n}", dependencies=[Depends(limit_api)])
def surah(n: int, reciter: str = reader.DEFAULT_RECITER):
    if not 1 <= n <= 114:
        raise HTTPException(404, "No such surah.")
    reciter = _reciter(reciter)
    s = reader.get_surah(n)
    return {"n": n, "basmala": "" if n in reader.NO_BASMALA_HEADER else reader.load()["basmala"],
            "verses": [{"a": v["a"], "ar": v["ar"], "en": v["en"], "audio": reader.audio_url(reciter, n, v["a"])}
                       for v in s["verses"]]}


@app.get("/api/stories", dependencies=[Depends(limit_api)])
def api_stories():
    return [{"id": x["id"], "group": x["group"], "title": x["title"], "summary": x["summary"],
             "themes": x.get("themes", [])} for x in stories.load()]


@app.get("/api/story/{story_id}", dependencies=[Depends(limit_api)])
def api_story(story_id: str, reciter: str = reader.DEFAULT_RECITER):
    reciter = _reciter(reciter)
    st = stories.get(story_id)
    if not st:
        raise HTTPException(404, "No such story.")
    return {"id": st["id"], "group": st["group"], "title": st["title"], "summary": st["summary"],
            "themes": st.get("themes", []),
            "passages": [{"title": p["title"], "quran": p["quran"],
                          "verses": [{"a": v["a"], "ar": v["ar"], "en": v["en"],
                                      "audio": reader.audio_url(reciter, v["surah"], v["a"])}
                                     for v in stories.passage_verses(p)]} for p in st["passages"]],
            "hadith": [h for h in (content.resolve_ref(r) for r in st["hadith"]) if h]}


@app.get("/api/quiz", dependencies=[Depends(limit_api)])
def api_quiz(category: str = "mixed", n: int = 10):
    return quiz.build_quiz(category, min(max(n, 1), 15))


app.mount("/", StaticFiles(directory=config.ROOT / "frontend", html=True), name="web")
