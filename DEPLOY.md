# Deploying DeenGuide (API + mobile frontend)

The Android app will be a thin WebView that loads this server, so the server must be online, on HTTPS.

## 1. Check locally
```bash
pip install -r requirements.txt
pytest tests/test_api.py            # API wiring: limits, validation, CORS (no API keys needed)
uvicorn api:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000 and try Chat, Daily, Read and Quiz.

## 2. Clean the repo (once, before pushing)
```bash
git rm -r --cached storage          # chat history + search index should not live in git
git rm -- "..gitignore"             # stray empty file
git add -A && git commit -m "Production API: CORS, rate limits, Docker, Render" && git push
```
`git rm --cached` keeps your local `storage/` folder. `.env` is already ignored (checked: it is not in the repo).
Note: the earlier commits still contain `storage/chat_checkpoints.sqlite`, so your past test chats are readable in the
history of a public repo. If any were private, make the repo private or purge the history (`git filter-repo`).

## 3. Deploy on Render
1. Push the repo to GitHub.
2. Render Dashboard -> **New -> Blueprint** -> select the repo. It reads `render.yaml`.
3. Enter `GOOGLE_API_KEY` (and `OPENAI_API_KEY` if you want the fallback model) when asked.
4. Deploy. The first build takes several minutes (PyTorch, embedding model, search index are built into the image).
5. Your URL is `https://deenguide-xxxx.onrender.com`.

The service needs about 2 GB RAM and a persistent disk, which means a paid plan (`standard` in `render.yaml`);
check current pricing on render.com. The free plan has neither.

**Any other host / VPS:**
```bash
docker build -t deenguide .
docker run -d --restart unless-stopped -p 127.0.0.1:8000:8000 -v deenguide-data:/data --env-file .env deenguide
```
Put Caddy in front for HTTPS (`yourdomain.com { reverse_proxy 127.0.0.1:8000 }`) and keep the default
`CLIENT_IP_HEADER=x-forwarded-for` (Caddy sets it).

## 4. Test the public URL
```bash
curl https://YOUR-URL/healthz                                   # {"ok":true}
curl https://YOUR-URL/api/surahs | head -c 200
curl -X POST https://YOUR-URL/api/chat -H "Content-Type: application/json" \
     -d '{"question":"What does the Quran say about patience?","thread_id":"test1"}'
for i in 1 2 3 4 5 6 7 8; do curl -s -o /dev/null -w "%{http_code} " -X POST https://YOUR-URL/api/chat \
     -H "Content-Type: application/json" -d '{"question":"hi","thread_id":"t"}'; done   # ends in 429
```
Then open the URL in your phone's browser and use every tab.

## Settings (environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `GOOGLE_API_KEY`, `OPENAI_API_KEY` | - | model keys (server side only, never in the app) |
| `CHAT_PER_MINUTE` / `CHAT_PER_DAY` | 6 / 60 | per-visitor limits on `/api/chat` |
| `CHAT_GLOBAL_PER_DAY` | 3000 (1000 in render.yaml) | hard cap on answers per 24 h across everyone = your cost ceiling |
| `API_PER_MINUTE` | 120 | per-visitor limit on the other endpoints |
| `CLIENT_IP_HEADER` | `x-forwarded-for` | where the visitor IP comes from (`cf-connecting-ip,x-forwarded-for` on Render) |
| `CORS_ORIGINS` | `*` | allowed web origins (no cookies are used) |
| `ENABLE_DOCS` | off | `1` exposes `/docs` |

## Things to know
- **Also set a spending limit** in Google AI Studio / OpenAI billing. The app's limits are a first line of defence; the provider's cap is the real backstop.
- Per-visitor limits are best-effort (people on one mobile network can share an IP). `CHAT_GLOBAL_PER_DAY` is the exact limit.
- Limits are in memory and reset on restart. The app runs as ONE worker on purpose (SQLite + Chroma on one disk).
- `/api/chat` now returns `{"text", "suggestions", "confidence"}`. The long "How this answer was found" block is off by
  default on mobile; send `"transparency": true` to get it.
- Changing files in `data/` and redeploying rebuilds the search index automatically.
