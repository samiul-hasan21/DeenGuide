# DeenGuide - Quran & Sunnah Knowledge Assistant

LangChain + LangGraph + ChromaDB + Gradio. Answers only from a curated, cited collection.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add GOOGLE_API_KEY, OPENAI_API_KEY, LANGSMITH_API_KEY
python -m scripts.ingest_data   # builds ChromaDB from data/
python app.py
pytest                          # wiring tests, no API keys needed
```

## Where each requirement lives
| Requirement | File |
|---|---|
| 1 Prompts + structured output | `prompts.py`, `schemas.py` |
| 2 Model layer, fallback, LangSmith | `llm.py` (`with_fallbacks`, same schema); tracing via `.env` |
| 3 Tools | `retrieval.py`: `search_quran`, `search_hadith`, `search_reference_docs`; publish = `admin_graph.index_node` |
| 4 Memory | `graph.py` state (`messages`, `last_refs`) + SQLite checkpointer, keyed by `thread_id` |
| 5 Guardrails + approval | `guardrails.py`, `graph.validate_node`, `admin_graph.review_node` |
| 6 RAG + citations | `ingest.py`, `vectorstore.py`; citations built from metadata in `guardrails.hydrate_citations` |
| 7 LangGraph | `graph.py` (chat), `admin_graph.py` (publication) |
| Elective 1 RAG-Fusion | `graph.retrieve_node` + `retrieval.reciprocal_rank_fusion` |
| Elective 2 Pause/resume | `admin_graph.review_node` (`interrupt`) + `Command(resume=...)` in `app.py` |
| Bonus rewriting | `graph.rewrite_node` (also resolves "the first verse" via `last_refs`) |

## Anti-fabrication design
- The LLM never types citations: it returns evidence IDs; the app fills Quran/Hadith text and references from stored metadata. Invented IDs are dropped.
- Regex check rejects any `n:n` verse reference in prose that isn't in the evidence.
- An LLM safety check + deterministic checks gate the explanation; on failure only verified evidence is shown.
- No evidence -> the assistant says so. Crisis phrases short-circuit to a safety message. Ruling keywords force the scholar-referral note.

## Demos
1. Normal: "What does the Quran say about patience?"  2. RAG-Fusion: "How can I find peace when I'm worried about my future?" (inspect queries in LangSmith)
3. Follow-up: then "What does the first verse mean?"  4. Unsupported: ask about something outside your data
5. Fallback: `SIMULATE_PRIMARY_FAILURE=1`  6. Reviewer tab: upload a .txt/.pdf, restart the app, approve.

## Data (built from sources, not typed)
`python -m scripts.build_dataset` copies text from open datasets (fawazahmed0/quran-api, hadith-api) into
`data/quran.json` (54 verses, Saheeh International, Arabic Tanzil simple) and `data/hadith.json` (29 hadith:
Bukhari by Muhsin Khan, Muslim by Siddiqui). YOU curate which items via `data/curation/*.json`; use
`--search "word" --collection bukhari` to find more. Numbering: Bukhari = standard number; Muslim = standard
(Abd al-Baqi) number, sub-hadith as 2609a/b/c, matching sunnah.com. Spot-check ~10 on sunnah.com.

## Evaluation
`eval/eval_set.json` (46 cases) + `python -m scripts.run_eval`. See `DEMO_GUIDE.md` for the full run order.

## Still to do
- Check translation/dataset licences before you publish anything (open datasets, but verify terms).
- Add a few Tafsir / reference docs to `data/reference_docs/` or via the Reviewer tab.
- Real-key run: nothing LLM-dependent has been executed yet (wiring + scoring are unit-tested, 22 tests).
