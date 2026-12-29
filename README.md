# DeenGuide

DeenGuide is a Quran and Sunnah study assistant. Search for a topic, look up a verse such as `13:28`, or describe how you feel. Read the Arabic text alongside translations, listen to recitations and save reflections in your journal.

**[Android setup](android/README.md)** · **[Python quick start](#quick-start)** · **[GPLv3](LICENSE)** · **[Third-party notices](THIRD_PARTY_NOTICES.md)**

> DeenGuide is a study aid. Check explanations against the cited passages and ask a qualified scholar about personal religious rulings.

---

## Contents

1. [Design principles](#design-principles)
2. [Features](#features)
3. [How it works](#how-it-works)
4. [Quick start](#quick-start)
5. [Configuration](#configuration)
6. [Data](#data)
7. [Using the app](#using-the-app)
8. [Project structure](#project-structure)
9. [Testing and evaluation](#testing-and-evaluation)
10. [Settings and limits](#settings-and-limits)
11. [Troubleshooting](#troubleshooting)
12. [Privacy and safety](#privacy-and-safety)
13. [Credits and licences](#credits-and-licences)
14. [Known limitations and roadmap](#known-limitations-and-roadmap)

---

## Design principles

The Python app uses LangGraph for retrieval, review and explanation checks. The Android app has its own [local search and chat engine](android/offline/engine.js). The table below describes the Python implementation.

| Principle | How it is enforced in the code |
|---|---|
| **Never fabricate a reference** | The model only returns the *IDs* of the evidence it used. The app writes the Arabic text, translation and reference itself from stored data (`guardrails.hydrate_citations`). Invented IDs are dropped, and any verse number in the explanation that is not in the evidence is rejected. |
| **Refuse rather than guess** | If no relevant evidence is found, the answer says so and shows what was searched. |
| **Show the work** | Every answer can show a confidence estimate (with reasons), the searches that were run, and whether each source was found by keyword search, meaning search, or both. |
| **Rulings go to scholars** | Ruling requests receive the evidence plus a referral to a qualified scholar, never a verdict. |
| **Verify before display** | The explanation is checked against the evidence before anyone sees it (one rewrite attempt, then it is withheld and only verified sources are shown). |
| **Humans approve new knowledge** | A new Tafsir or reference document cannot influence answers until a reviewer approves it. |
| **Care in a crisis** | Messages suggesting self-harm skip search and receive a supportive message urging immediate help from real people. |
| **Personal data stays with the person** | Journal, bookmarks and quiz scores are saved only in the user's own browser, not on the server. |
| **Source texts** | Build scripts retrieve the selected Quran and hadith editions using the references in `data/curation/`. |

---

## Features

### Android

[Android releases](https://github.com/samiul-hasan21/DeenGuide/releases) · [Mobile guide](README-Mobile.md) · [In-app updates and release setup](UPDATES.md)

- **Worship** includes prayer times and reminders for 64 Bangladesh districts, location detection, a Khatam planner, tasbih, duas and daily routines.
- **Ask AI** searches all 6,236 verses and 88 hadith on the device. Try `13:28` or `১৩:২৮`. Check a quote or scan text from an image.
- **Library** offers 11 reciters, optional Bangla transliteration, English and Bangla translations, offline audio downloads, memorization practice and 125 stories. Choose **Life stories** for the 25 prophet accounts.
- **Quiz** offers four topics, 5, 10 or 15 questions, answer review and local score history.
- **Profile** includes your reading goal, saved items and a journal protected by your phone’s screen lock.

Plus uses a separate package from GitHub v2.1 and Free v3.1. You can keep those apps installed. Data stays with each installation.

The sections below describe the Python app and its shared content. For Android model settings, see [Android chat configuration](#android-chat-configuration).

### Chat
- Ask a question ("What does the Quran say about patience?"), describe a feeling ("I feel anxious about my future"), or ask for a story ("Tell me the story of Prophet Yusuf").
- **Hybrid search**: keyword search (BM25) and meaning-based (vector) search run together and are merged, so exact names and numbers *and* paraphrases are both found.
- **Confidence and retrieval transparency**: each answer ends with *How this answer was found*: a confidence score with reasons, the searches that were run, and how each source was found. It can be switched off in the sidebar.
- **Contextual follow-up questions**: clickable suggestions below the chat, based on what was just shown (for example "What does Quran 2:153 mean in simple words?", "Is there a hadith about this?", or the related story). They never repeat what you already asked.
- **Follow-up understanding**: "What does the first verse mean?" works, because the chat remembers the sources it just showed.
- **Everyday conversation**: greetings (including salam and Bangla), thanks, farewells and similar small talk are answered naturally, with no search and no model call.
- Saved chats (open, rename, delete, export as Markdown), source filters (Quran, Hadith, Reference documents, and Bukhari/Muslim), and live progress while it works.

### Today
A **verse and a hadith of the day** from the verified collection, with Arabic, translation, audio for the verse, and a reflection question. Nothing repeats until every item has been shown. Browse earlier days; save to a collection or reflect in your journal.

### Read & Listen
All 114 surahs, Arabic with English, verse-by-verse audio from six reciters that continues through the surah, and a **last-read mark** so you can return to where you stopped.

### Stories
The [collection](data/stories/stories.json) contains **125 entries** across three groups. There are 75 entries about prophets, 44 Quranic narratives and 6 hadith stories. Each entry links its summary to supporting passages. The Python chat can also retrieve a story directly without a model call.

### Quiz
5, 10 or 15 questions in Mixed, Quran, Hadith, or Islamic basics. Verse, surah and hadith questions are **generated from the verified data**, so the answers are always checked against the sources. Each answer has an explanation, and a review of mistakes follows. Scores are kept.

### Journal
A private place for reflections: mood, tags, an optional attached verse, search and filters, writing prompts, Markdown export, and backup/restore.

### Bookmarks and collections
Save any verse or the curated hadith, organise them into your own collections, add notes, and reflect on any of them in the journal.

### Reviewer (administrator)
Upload a Tafsir or reference document (PDF, TXT, MD). The system extracts and summarises it, flags risks, and **pauses for a human reviewer**. Only an explicit approval adds it to the searchable knowledge base. The pause survives an app restart.

---

## How it works

### Chat pipeline (LangGraph)

```
question
   │
   ▼
 rewrite ──► small talk? ────────────────► friendly reply (no search, no model)
   │   └──► story request? ──────────────► curated story + verses/hadith (no model)
   ▼
 classify ──► crisis? ───────────────────► supportive safety message
   │
   ▼
 retrieve (RAG-Fusion + hybrid search)
   │   several search phrasings × 3 collections; keyword + meaning merged
   ▼
 grade ──► not enough evidence? ──► widen the search once ──► still nothing: honest refusal
   │
   ▼
 generate ──► validate (citations + safety; one rewrite attempt) ──► respond
                                                        │
                                       answer + sources + confidence + follow-up suggestions
```

The chat graph is `deenguide/graph.py`; the document-approval graph is `deenguide/admin_graph.py`. State (conversation memory and paused approvals) is saved in SQLite, keyed by thread ID.

### Hybrid search (`keyword.py`, `hybrid.py`)

- **Meaning search** (vector, `all-MiniLM-L6-v2` in ChromaDB) understands that "I'm worried about tomorrow" relates to trust in Allah, but can blur exact names and numbers.
- **Keyword search** (BM25, written from scratch, no extra dependency) finds exact words, surah names, "Bukhari 6116" and "2:153", but misses paraphrases.
- The two ranked lists are merged with weighted **Reciprocal Rank Fusion**. Each result records which method found it.
- If one method fails (for example the embedding model is unavailable), the other still works.
- On the 46-question evaluation set, keyword search alone finds an expected source for 23 of 36 answerable questions (64%); the misses are the paraphrase and emotional questions that meaning search covers. Run `python -m scripts.run_eval` and `python -m scripts.run_eval --vector-only` to measure what hybrid adds with your own embeddings.

### Confidence (`confidence.py`)

A rule-based score from 0 to 100 (High 75+, Medium 50 to 74, Low below 50), with a plain-language reason for every point. It is **not a probability**. It rewards sources found by both methods, sources matched by many search phrasings, several supporting sources, and a passed relevance check; it lowers the score when a wider search was needed, when the first draft failed the safety check, or when the explanation was withheld.

### Follow-up suggestions (`suggestions.py`)

Built from the verses and hadith that were just shown, related stories, the type of question, and what you have already asked. No model call is needed.

### Where personal data lives

Journal, bookmarks, collections, quiz scores and the last-read mark are stored in the browser's `localStorage`. The server passes them through to display and update them but does not save them. Each browser or device has its own; clearing browser data erases them, so use **Download backup**.

---

## Quick start

**Requirements:** Python 3.10 or newer, and API keys for the language models (Gemini for the primary model; a second provider for the fallback, see below).

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate            # macOS / Linux
.venv\Scripts\Activate.ps1           # Windows PowerShell

# 2. Install
pip install -r requirements.txt      # the first install downloads large libraries; be patient

# 3. Configure (add your keys)
cp .env.example .env                 # Windows: copy .env.example .env

# 4. Build the search index (first run downloads the embedding model)
python -m scripts.ingest_data

# 5. Run
python app.py                        # opens http://127.0.0.1:7860
```

**Check each layer separately** (recommended on a first run):

```bash
python -m scripts.smoke_test 1       # keys present?
python -m scripts.smoke_test 3       # search works (no language model needed)
python -m scripts.smoke_test 4       # primary model works
python -m scripts.smoke_test 5       # fallback model works
python -m scripts.chat_cli --thread demo   # chat in the terminal
```

Re-run `python -m scripts.ingest_data` whenever the data changes. It is safe to repeat; nothing is duplicated.

---

## Configuration

### Android chat configuration

Chat works offline without an account. Configured APKs use Gemini (`gemini-3.5-flash`) and automatically fall back to `openrouter/free` on availability failures, then to local sources. Bundled keys never select the paid OpenRouter fallback. Gemini pricing and quotas depend on the owner’s account. Users can disable online chat or the fallback in Chat options. Explain verse uses only the free router. Builds without bundled credentials retain optional session-key entry. See [mobile setup](README-Mobile.md#build-on-github).

### Python configuration

For local Python development, copy `.env.example` to `.env` if you have not already configured it. **Never commit `.env`.** The following defaults apply to the Python app.

| Setting | Default | Purpose |
|---|---|---|
| `GOOGLE_API_KEY` | | Gemini (primary model) |
| `OPENAI_API_KEY` | | Fallback model (when `FALLBACK_PROVIDER=openai`) |
| `PRIMARY_MODEL` | `gemini-2.5-flash` | Model name your key can use. Model names change, so see [Troubleshooting](#troubleshooting). |
| `FALLBACK_PROVIDER` | `openai` | Service for the fallback: `openai`, `google` or `openrouter` |
| `FALLBACK_MODEL` | `gpt-4o-mini` | Used when the primary fails (OpenRouter names look like `openai/gpt-4o-mini`) |
| `OPENROUTER_API_KEY` | | Only if `FALLBACK_PROVIDER=openrouter` |
| `SIMULATE_PRIMARY_FAILURE` | `0` | Set to `1` to force the primary to fail, so you can see the fallback work |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | | Traces the whole workflow (optional) |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embeddings for meaning search |
| `REVIEWER_TOKEN` | `change-me` | Password for approving documents. **Change it.** |
| `HYBRID_SEARCH` | `1` | `0` = meaning (vector) search only |
| `HYBRID_VECTOR_WEIGHT`, `HYBRID_KEYWORD_WEIGHT` | `1.0` | How much each method counts when merged |

**The fallback model is optional.** `FALLBACK_PROVIDER` chooses the service (`openai`, `google` or `openrouter`); set `FALLBACK_MODEL` and the matching key (`OPENAI_API_KEY`, `GOOGLE_API_KEY` or `OPENROUTER_API_KEY`). If the fallback's key is missing, the app prints one warning and carries on with the primary model alone. If the primary is the one that is missing, the fallback is used alone. If neither is set up, the chat says so plainly. Choose a model that supports tool calling.

---

## Data

| What | Size | Where it comes from |
|---|---|---|
| Curated verses (Python chat, Today and quiz) | 151 | [Dataset builder](scripts/build_dataset.py), Saheeh International translation and Tanzil simple-script Arabic |
| Curated hadith | 88 (54 Bukhari, 34 Muslim) | Muhsin Khan (Bukhari) and Abdul Hamid Siddiqui (Muslim) translations |
| Full Quran for reading and Android Chat | 6,236 verses | `scripts/build_reader_data.py` |
| Bangla reader | 6,236 verses | [QuranEnc, Dr. Abu Bakr Muhammad Zakaria](https://quranenc.com/en/browse/bengali_zakaria), version 1.1.1 |
| Stories | 125 | `data/stories/stories.json` (curated; text read from the verified data) |
| Quiz basics | 33 questions, 34 terms | `data/quiz/` |
| Evaluation questions | 46 | `eval/eval_set.json` |

**No Quran or hadith text is typed by hand.** You choose *which* items in `data/curation/*.json`; the scripts fetch the text and record where it came from. Muslim hadith use the standard numbering (sub-hadith as `2557b`) so they match sunnah.com. Please spot-check new entries there.

**Adding content**
```bash
# verses or hadith: edit data/curation/quran_refs.json or hadith_refs.json, then
python -m scripts.build_dataset
python -m scripts.build_dataset --search "patience" --collection bukhari    # find hadith by wording
python -m scripts.ingest_data

# a story: add an entry to data/stories/stories.json (summary, aliases, passages like "12:4-20", hadith ids)
python -m pytest        # checks every verse range and hadith id in every story
python -m scripts.ingest_data
```

Story summaries are written for DeenGuide, kept short, and limited to what the cited verses and hadith say. They are labelled as summaries in the app; the verses and hadith are the sources. Please have a knowledgeable person review them before you publish.

---

## Using the app

| Tab | What you can do |
|---|---|
| **Chat** | Ask, describe a feeling, or request a story; click follow-up suggestions; filter sources; save, rename and export chats; turn *Show how answers were found* on or off. |
| **Today** | See the verse and hadith of the day; browse earlier days; save or reflect. |
| **Read & Listen** | Read any surah, listen verse by verse, pick a reciter, mark where you stopped, save a verse or reflect on it. Audio streams from EveryAyah.com and needs internet. |
| **Stories** | Read a story with all its verses and hadith; filter by group; "Surprise me". |
| **Quiz** | Choose a topic and length; get explanations and a review. |
| **Journal** | Write reflections, search and filter, back up and restore. |
| **Bookmarks** | Collections, notes, move and remove. |
| **Reviewer** | Upload a document, review the proposed summary and risk flags, then approve or reject with your name and `REVIEWER_TOKEN`. |

---

## Project structure

```
LICENSE                     GNU General Public License version 3
THIRD_PARTY_NOTICES.md      Sources, attributions and redistribution terms
android/                    Android project, asset builder and offline chat engine
frontend/                   Mobile interface, reader, prayer tools and bundled notices
app.py                      Gradio app: Chat, Today, Read & Listen, Stories, Quiz, Journal, Bookmarks, Reviewer
deenguide/
  graph.py                  Chat workflow (LangGraph): rewrite, classify, retrieve, grade, generate, validate, respond
  admin_graph.py            Document approval workflow with a durable pause (interrupt)
  keyword.py                BM25 keyword search (from scratch)
  hybrid.py                 Merges keyword + meaning search (weighted Reciprocal Rank Fusion)
  retrieval.py              Search tools: search_quran, search_hadith, search_reference_docs
  confidence.py             Rule-based confidence with reasons
  suggestions.py            Contextual follow-up questions
  stories.py                Story data, matching of story questions, verses for search
  guardrails.py             Crisis and ruling detection, citation checks, small-talk rules
  llm.py, prompts.py, schemas.py   Model layer (primary + fallback), one prompt per task, Pydantic outputs
  ingest.py, vectorstore.py        Loading, chunking, ChromaDB
  render.py, cards.py              Formatting answers (markdown) and the tab pages (HTML, escaped)
  reader.py, daily.py, quiz.py     Read & Listen, daily selection, quiz generation
  userdata.py, content.py          Journal/bookmarks logic; verse and hadith lookup
  ui_extras.py                     Gradio wiring for Today, Stories, Quiz, Journal, Bookmarks
  chat_service.py, conversations.py, filters.py, persistence.py, evaluation.py, config.py
scripts/
  build_dataset.py          Build quran.json / hadith.json from the curation lists
  build_reader_data.py      Build the full Quran file for reading
  ingest_data.py            Build the ChromaDB collections
  run_eval.py               Run the evaluation (add --vector-only to compare)
  smoke_test.py, chat_cli.py       First-run checks; terminal chat
data/                       quran.json, hadith.json, curation/, reader/, stories/, quiz/, reference_docs/
eval/eval_set.json          46 evaluation questions
tests/                      480 automated tests
storage/                    Created at run time (search index, saved chats): not committed
```

---

## Testing and evaluation

```bash
python -m pytest             # 480 tests, no API keys or internet needed
```

The tests run the real chat and approval workflows with stand-in models, and cover: citation integrity, safety validation, small talk, stories, hybrid search and fusion, confidence, follow-up suggestions, the daily selection, the quiz generator (hundreds of generated quizzes are validated), and personal-data handling including damaged or hostile input.

**Evaluation with real models** (needs your keys and an ingested index):
```bash
python -m scripts.run_eval                        # all 46 questions: results in eval/results/
python -m scripts.run_eval --vector-only          # same questions without keyword search
python -m scripts.run_eval --simulate-outage --limit 10    # primary model forced to fail: fallback run
```

It reports retrieval hit rate against a plain single-query baseline, citation integrity against the source files, invented verse references, and refusal, crisis and scholar-referral behaviour. Faithfulness of explanations is judged by hand on a sample (the CSV has columns for it), because the pipeline's own validator cannot grade itself.

---

## Settings and limits

| Setting | Value | Where |
|---|---|---|
| Document chunk size and overlap | 900 and 120 characters | `ingest.py` |
| Verses and hadith | stored whole, never chunked | |
| Results per search query, per collection | 6 | `config.RETRIEVAL_K` |
| Evidence items kept per collection | 3 (more after the one wider search) | `config.EVIDENCE_PER_COLLECTION` |
| Search phrasings per question | 3 (5 on the wider search) | `graph.py` |
| Wider-search retries | 1 | `config.MAX_RETRIEVAL_RETRIES` |
| Conversation history used to resolve "the first verse" | last 6 messages, 400 characters each | `graph.py` |
| Embedding model input | about 256 tokens (longer hadith are matched on their opening) | model limit |
| Upload limit (reviewer) | 25 MB | `config.MAX_UPLOAD_MB` |
| Journal limits | 2,000 entries, 8,000 characters each | `userdata.py` |

The context window is that of the language model you choose; the app never comes close to it (a typical request sends a few thousand tokens). Each question makes about six model calls, so free-tier rate limits are the practical constraint.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| `source .venv/bin/activate` fails on Windows | Use `.venv\Scripts\Activate.ps1`. If scripts are blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| `GoogleModelNotFoundError` | The model name in `PRIMARY_MODEL` is not available to your key. List yours: `python -c "from dotenv import load_dotenv; load_dotenv(); from google import genai; c=genai.Client(); [print(m.name) for m in c.models.list()]"`, then set a current Flash model in `.env` (without the `models/` prefix) and restart. |
| `OpenAIError`, or "The AI model is not set up" | A key is missing for the model it names. Add it to `.env` (the key must match `FALLBACK_PROVIDER`), or leave the fallback unset to use the primary alone. Then restart. |
| `429` / "no credits remaining" | A rate limit or an empty balance. Test each model alone with `smoke_test 4` and `5`. A fallback only helps if its provider works. |
| The chat seems stuck | Watch the live status steps in the chat, and read the terminal where `python app.py` runs. |
| "Explanation withheld by the safety validator" | The checker rejected the draft twice. The terminal prints `[validator] attempt N rejected: <reason>`. A stronger model usually fixes it. |
| Search returns nothing, or answers look stale | Run `python -m scripts.ingest_data`. If you changed `EMBEDDING_MODEL`, delete `storage/chroma` first. |
| Changes to `.env` have no effect | Restart the app; `.env` is read at startup. |
| Audio does not play | It streams from EveryAyah.com and needs internet. Try another reciter. |
| Journal or bookmarks are gone | They live in that browser only. Restore from a backup (Journal tab, *Backup and restore*). |
| Odd behaviour in the interface | `pip install -U "gradio>=5,<6"` (developed and tested with Gradio 5.50). |
| Port 7860 already in use | Close the other copy; Gradio will otherwise move to the next port. |

---

## Privacy and safety

- **Android credentials** in a configured APK can be recovered by anyone with a copy. Keep these builds in draft releases for trusted recipients only. Use dedicated keys with spending limits and rotate any exposed keys. Public distribution should use a keyless build or a server-side gateway.
- **Private mode** controls Android chat history. Online explanations still send the question to an AI service. If backup is enabled and used, OpenRouter and its model provider receive the current question and relevant passages without the earlier conversation.
- **Python credentials** belong in the server environment or an untracked local `.env` file.
- **Personal data**: see [Where personal data lives](#where-personal-data-lives). Exported files are created in the browser, not on the server.
- **Reviewer token**: change `REVIEWER_TOKEN` before sharing the app. It is a simple shared secret for a demo; a public deployment needs real login and roles.
- **Public deployment**: the chat spends your model credits, so add rate limits and spending caps first.
- **Crisis messages** receive a supportive message and no search results.
- **Rulings** receive evidence plus a referral to a qualified scholar.

---

## Credits and licences

DeenGuide’s original source code is licensed under the [GNU General Public License, version 3](LICENSE). You may use, modify and redistribute the software under its terms. When sharing a downloadable APK, keep the licence and copyright notices and make the matching source code and build scripts available alongside it.

The Quran text, translations, hadith editions, recitations, location data and third-party software retain their own terms. See [Third-party notices](THIRD_PARTY_NOTICES.md) for the source editions, licence links and distribution checklist.

- **Quran** — Arabic text from the [Tanzil Project](https://tanzil.net/), English translation by Saheeh International and Bangla translation and footnotes by [Dr. Abu Bakr Muhammad Zakaria via QuranEnc](https://quranenc.com/en/browse/bengali_zakaria).
- **Hadith** — Sahih al-Bukhari and Sahih Muslim, with English translations by Muhsin Khan and Abdul Hamid Siddiqui, respectively.
- **Recitation and prayer times** — audio streamed from [EveryAyah](https://everyayah.com/), calculations by [Adhan JS](https://github.com/batoulapps/adhan-js) and Bangladesh district data from [Open Admin Data](https://github.com/open-admin-data/bangladesh-administrative-divisions).

---

## Known limitations and roadmap

- **Python chat collection**: 151 curated verses and 88 hadith, so many valid questions get an honest refusal. Grow it through the curation lists.
- **Language coverage** varies by feature. The Android reader offers Bangla translation and footnotes. Android Chat supports Bangla explanations but displays source passages in Arabic and English.
- **Story summaries are written for DeenGuide** and need review by someone knowledgeable.
- **Confidence is a heuristic**, not a probability.
- **Quality depends on the language model and embeddings** you configure; measure with `run_eval`.
- **Streaming** shows pipeline progress and then reveals the validated answer; raw tokens are not streamed, because the answer must pass the safety check first.
- **Android app**: see [Android setup and offline Chat](android/README.md) for local search, Gemini availability and reminder settings.
- Not yet built: multi-agent design (deliberately skipped), cloud deployment, login, a larger evaluation set.
