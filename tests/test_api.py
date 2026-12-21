"""API wiring tests: validation, response shape, error mapping, CORS and rate limits.
No API keys needed: the LangGraph chat graph is replaced by a fake."""
import os

os.environ["WARMUP"] = "0"          # don't load models during tests

import pytest
from fastapi.testclient import TestClient

import api
from deenguide.llm import ModelConfigError


class FakeGraph:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    def invoke(self, inputs, cfg):
        self.calls.append((inputs, cfg))
        if self.error:
            raise self.error
        return self.result


@pytest.fixture(autouse=True)
def fresh_limiter(monkeypatch):
    monkeypatch.setattr(api, "limiter", api.RateLimiter())


@pytest.fixture
def client():
    return TestClient(api.app)


def use_graph(monkeypatch, g):
    monkeypatch.setattr(api, "graph", lambda: g)
    return g


def test_health(client):
    assert client.get("/healthz").json() == {"ok": True}


def test_chat_returns_text_suggestions_confidence(client, monkeypatch):
    g = use_graph(monkeypatch, FakeGraph({"final_text": "Answer", "suggestions": ["Next?"],
                                          "confidence": {"level": "High", "score": 90, "reasons": []}}))
    r = client.post("/api/chat", json={"question": " patience? ", "thread_id": "abc-123"})
    assert r.status_code == 200
    assert r.json() == {"text": "Answer", "suggestions": ["Next?"],
                        "confidence": {"level": "High", "score": 90, "reasons": []}}
    inputs, cfg = g.calls[0]
    assert inputs["question"] == "patience?"
    assert inputs["transparency"] is False                 # the long trace block is opt-in on mobile
    assert cfg["configurable"]["thread_id"] == "abc-123"


def test_chat_transparency_flag_is_passed(client, monkeypatch):
    g = use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    client.post("/api/chat", json={"question": "q", "thread_id": "t", "transparency": True})
    assert g.calls[0][0]["transparency"] is True


def test_chat_missing_optional_fields(client, monkeypatch):
    use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    r = client.post("/api/chat", json={"question": "q", "thread_id": "t"}).json()
    assert r["suggestions"] == [] and r["confidence"] is None


@pytest.mark.parametrize("body", [
    {"question": "   ", "thread_id": "t"},
    {"question": "x" * 1001, "thread_id": "t"},
    {"question": "q", "thread_id": "!!!"},
])
def test_chat_validation(client, monkeypatch, body):
    use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    assert client.post("/api/chat", json=body).status_code == 400


def test_thread_id_is_sanitised(client, monkeypatch):
    g = use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    client.post("/api/chat", json={"question": "q", "thread_id": "a/b c;" + "z" * 100})
    assert g.calls[0][1]["configurable"]["thread_id"] == ("abc" + "z" * 100)[:64]


def test_missing_model_config_is_503_without_leaking_details(client, monkeypatch):
    use_graph(monkeypatch, FakeGraph(error=ModelConfigError("GOOGLE_API_KEY is not set in your .env file")))
    r = client.post("/api/chat", json={"question": "q", "thread_id": "t"})
    assert r.status_code == 503
    assert "GOOGLE_API_KEY" not in r.text


def test_unexpected_error_is_503(client, monkeypatch):
    use_graph(monkeypatch, FakeGraph(error=RuntimeError("boom")))
    r = client.post("/api/chat", json={"question": "q", "thread_id": "t"})
    assert r.status_code == 503 and "boom" not in r.text


def test_chat_per_minute_limit(client, monkeypatch):
    monkeypatch.setattr(api, "CHAT_PER_MINUTE", 3)
    use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    codes = [client.post("/api/chat", json={"question": "q", "thread_id": "t"}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    r = client.post("/api/chat", json={"question": "q", "thread_id": "t"})
    assert int(r.headers["Retry-After"]) > 0 and "Too many" in r.json()["detail"]


def test_global_daily_cap_applies_to_everyone(client, monkeypatch):
    monkeypatch.setattr(api, "CHAT_GLOBAL_PER_DAY", 2)
    use_graph(monkeypatch, FakeGraph({"final_text": "x"}))
    codes = [client.post("/api/chat", json={"question": "q", "thread_id": "t"},
                         headers={}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_rejected_calls_do_not_use_up_the_limit():
    lim = api.RateLimiter()
    rules = [("a", 1, 60), ("b", 5, 60)]
    assert lim.check(rules) == 0
    assert lim.check(rules) > 0            # blocked by "a"
    assert len(lim._hits["b"]) == 1        # "b" was not charged for the blocked attempt


def test_limiter_window_expires(monkeypatch):
    lim = api.RateLimiter()
    t = [1000.0]
    monkeypatch.setattr(api.time, "monotonic", lambda: t[0])
    assert lim.check([("k", 1, 60)]) == 0
    assert lim.check([("k", 1, 60)]) > 0
    t[0] += 61
    assert lim.check([("k", 1, 60)]) == 0


def _req(headers, host="10.0.0.1"):
    from starlette.requests import Request
    return Request({"type": "http", "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
                    "client": (host, 1234)})


def test_client_ip_from_forwarding_header(monkeypatch):
    monkeypatch.setattr(api, "CLIENT_IP_HEADERS", ["cf-connecting-ip", "x-forwarded-for"])
    assert api._client_ip(_req({"x-forwarded-for": "203.0.113.7, 10.1.1.1"})) == "203.0.113.7"
    assert api._client_ip(_req({"cf-connecting-ip": "198.51.100.2", "x-forwarded-for": "203.0.113.7"})) == "198.51.100.2"
    assert api._client_ip(_req({"x-forwarded-for": "2001:db8::1"})) == "2001:db8::1"


def test_client_ip_ignores_garbage_and_falls_back(monkeypatch):
    monkeypatch.setattr(api, "CLIENT_IP_HEADERS", ["x-forwarded-for"])
    assert api._client_ip(_req({"x-forwarded-for": "not-an-ip"})) == "10.0.0.1"
    assert api._client_ip(_req({})) == "10.0.0.1"


def test_cors_headers(client):
    r = client.get("/api/surahs", headers={"Origin": "https://appassets.androidplatform.net"})
    assert r.headers["access-control-allow-origin"] == "*"
    pre = client.options("/api/chat", headers={"Origin": "https://x.example",
                                               "Access-Control-Request-Method": "POST",
                                               "Access-Control-Request-Headers": "content-type"})
    assert pre.status_code == 200


def test_content_endpoints_and_other_limit(client, monkeypatch):
    assert len(client.get("/api/surahs").json()) == 114
    assert client.get("/api/surah/1").json()["verses"]
    assert client.get("/api/surah/115").status_code == 404
    assert len(client.get("/api/quiz?n=3").json()) == 3
    assert client.get("/api/daily?day=2026-12-16").json()["ayah"]
    monkeypatch.setattr(api, "API_PER_MINUTE", 2)
    api.limiter = api.RateLimiter()
    codes = [client.get("/api/surahs").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_reciter_choice(client):
    a = client.get("/api/surah/1").json()["verses"][0]["audio"]
    h = client.get("/api/surah/1?reciter=husary").json()["verses"][0]["audio"]
    assert a != h and "Husary" in h
    assert client.get("/api/surah/1?reciter=nobody").json()["verses"][0]["audio"] == a     # unknown -> default
    assert "Husary" in client.get("/api/story/adam?reciter=husary").json()["passages"][0]["verses"][0]["audio"]


def test_stories(client, monkeypatch):
    monkeypatch.setattr(api, "API_PER_MINUTE", 100000)      # this test fetches every story in a row
    lst = client.get("/api/stories").json()
    assert len(lst) >= 20 and {"id", "title", "group", "summary", "themes"} <= set(lst[0])
    for item in lst:                                    # every story must resolve, with real verse text
        r = client.get("/api/story/" + item["id"])
        assert r.status_code == 200, item["id"]
        d = r.json()
        assert d["passages"] or d["hadith"]
        assert all(v["ar"] and v["en"] and v["audio"].startswith("https://") for p in d["passages"] for v in p["verses"])
    assert client.get("/api/story/nope").status_code == 404


def test_frontend_and_docs(client):
    assert client.get("/").status_code == 200           # frontend/index.html
    assert client.get("/docs").status_code == 404 or os.getenv("ENABLE_DOCS") == "1"
