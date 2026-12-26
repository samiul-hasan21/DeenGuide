"""Run after a normal, keyless asset sync. Use fake credentials and mock all external AI calls."""
import os
import json
import subprocess
import sys
from pathlib import Path

config = Path("android/app/src/main/assets/www/config.js")
sync = [sys.executable, "android/sync_assets.py"]
gemini, router = "sample-gemini-only", "sample-router-only"
env = dict(os.environ, DG_EMBED_KEYS="1", GOOGLE_API_KEY=gemini, OPENROUTER_API_KEY=router)

def prepare(**changes):
    result = subprocess.run(sync, env={**env, **changes}, capture_output=True, text=True)
    assert all(secret not in result.stdout+result.stderr for secret in (gemini, router))
    return result.returncode

def run_browser():
    from screen import page, click, ev, b
    calls = []
    def respond(route):
        req = route.request
        data = req.post_data_json
        if "googleapis.com" in req.url:
            assert "gemini-3.5-flash" in req.url
            assert req.headers.get("x-goog-api-key") == gemini
            assert "authorization" not in req.headers
            calls.append("gemini")
            return route.fulfill(status=429, json={})
        assert req.headers.get("authorization") == "Bearer "+router
        assert "x-goog-api-key" not in req.headers
        calls.append(data["model"])
        if len(calls)==2:
            return route.fulfill(status=503,json={})
        result={"explanation":"Simulated response.","used_evidence_ids":["quran:13:28"],"ref":"13:28"}
        route.fulfill(status=200,json={"choices":[{"finish_reason":"stop","message":{"content":json.dumps(result)}}]})
    page.route("https://generativelanguage.googleapis.com/**", respond)
    page.route("https://openrouter.ai/**", respond)
    try:
        assert ev("chatEnabled() && DG_SESSION.bundled")
        click("tab chat")
        click("assistant")
        assert not page.locator("input[type=password]").count()
        click("setChat")
        ev("send('Explain Quran 13:28')")
        assert calls==["gemini","openrouter/free"],calls
        assert ev("chat[0].text.includes('Quran 13:28')")
        ev("send('Explain Quran 13:28')")
        assert calls==["gemini","openrouter/free"]*2,calls
        assert ev("chat[1].text.includes('Simulated response.')")
        ev("act.explain('13:28')")
        assert not page.locator("#sessionKey").count()
        click("requestNote 13:28")
        page.wait_for_function("document.querySelector('#explanation').innerText.includes('Simulated response.')",timeout=3000)
        assert calls[-1]=="openrouter/free"
        click("close")
        click("assistant")
        page.uncheck("#onlineEnabled")
        assert not page.locator("#paid").count()
        click("setChat")
        page.reload()
        page.wait_for_selector("nav button")
        assert ev("!chatEnabled() && !DG_SESSION.paid")
        ev("send('Explain Quran 13:28')")
        assert len(calls)==5
        click("tab chat")
        click("assistant")
        page.check("#onlineEnabled")
        click("setChat")
        assert ev("chatEnabled()")
        for value in (gemini,router):
            assert value not in ev("document.body.innerText+JSON.stringify(localStorage)")
    finally:
        b.close()

if __name__=="__main__":
    if config.exists() and ("gemini" in config.read_text() or "openrouter" in config.read_text()):
        raise SystemExit("Use a clean test workspace without existing provider keys.")
    try:
        assert prepare(GOOGLE_API_KEY="")!=0
        assert prepare(OPENROUTER_API_KEY="")!=0
        assert prepare()==0
        run_browser()
    finally:
        assert prepare(DG_EMBED_KEYS="0")==0
        assert all(secret not in config.read_text() for secret in (gemini,router))
    print("Provider injection, automatic fallback, offline preferences and clean rebuild passed.")
