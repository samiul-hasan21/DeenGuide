"""Builds android/app/src/main/assets/www from the web app + data. Run it before every Android build.
   python android/sync_assets.py
The Gemini key comes from the GOOGLE_API_KEY environment variable (GitHub secret) or from your local .env file."""
import json, os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "android/app/src/main/assets/www"
shutil.rmtree(OUT, ignore_errors=True)
(OUT / "data").mkdir(parents=True)

def env(name):
    if os.environ.get(name):
        return os.environ[name].strip()
    f = ROOT / ".env"
    if f.exists():
        m = re.search(rf"^{name}\s*=\s*(.+)$", f.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip().strip('"\'')
    return ""

html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
marker = "<script>\nconst BASE"
assert marker in html and "DG_LOCAL" in html, "frontend/index.html is not the new version"
html = html.replace(marker, '<script src="config.js"></script>\n<script src="engine.js"></script>\n' + marker, 1)
(OUT / "index.html").write_text(html, encoding="utf-8")
shutil.copy(ROOT / "android/offline/engine.js", OUT / "engine.js")

for asset in ("Adhan.js", "Adhan-LICENSE.txt", "reader-tools.js", "prayers.js",
              "bengali_zakaria.json", "QuranJSON-LICENSE.txt", "SOURCES.txt"):
    shutil.copy(ROOT / "frontend" / asset, OUT / asset)

D = ROOT / "data"
for src, name in [("reader/quran_full.json", "quran_full"), ("quran.json", "quran"), ("hadith.json", "hadith"),
                  ("stories/stories.json", "stories"), ("quiz/basics.json", "basics"), ("quiz/vocabulary.json", "vocabulary")]:
    shutil.copy(D / src, OUT / "data" / f"{name}.json")

key, model = env("GOOGLE_API_KEY"), env("APP_MODEL") or "gemini-3.5-flash-lite"   # PRIMARY_MODEL (PC app) is not reused: models get retired
(OUT / "config.js").write_text("window.DG_CFG=" + json.dumps({"gemini": key, "model": model}) + ";\n", encoding="utf-8")
print(f"assets ready in {OUT}  |  chat key: {'FOUND' if key else 'MISSING (chat will say it is not set up)'}")
