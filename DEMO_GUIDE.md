# Running DeenGuide for the first time, and the 6 demos

Work through the phases IN ORDER. Each one isolates a different failure source, so when something
breaks you know where to look.

## Phase 0 - Setup (10 min)
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt                           # first run downloads torch/sentence-transformers: slow, be patient
cp .env.example .env                                      # then edit .env
```
Keys you need:
- `GOOGLE_API_KEY` - from Google AI Studio (Gemini).
- `OPENAI_API_KEY` - platform.openai.com (needs a little credit; the fallback uses it).
- `LANGSMITH_API_KEY` - smith.langchain.com -> Settings -> API Keys. Free tier is enough.

LangSmith needs only these lines in `.env` (nothing in code): 
```
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=deenguide
```
Both LangChain and LangGraph read them automatically, so the WHOLE graph is traced, not just LLM calls.

## Phase 1 - Prove each layer separately
```bash
python -m scripts.build_dataset      # (optional) rebuild data/quran.json + hadith.json from the curation lists
python -m scripts.smoke_test 1       # keys present?
python -m scripts.smoke_test 2       # ingest -> ChromaDB (first run downloads the embedding model)
python -m scripts.smoke_test 3       # retrieval with NO LLM: each collection should return ids, not EMPTY
python -m scripts.smoke_test 4       # Gemini structured output works
python -m scripts.smoke_test 5       # OpenAI structured output works
python -m scripts.smoke_test 6       # forced Gemini failure -> OpenAI answers (fallback)
```
Likely problems:
- Step 3 EMPTY -> ingest didn't run, or `storage/chroma` was created by a different embedding model (delete `storage/chroma`, re-ingest).
- Step 4 fails but 5 works -> model name. Set `PRIMARY_MODEL` in `.env` to a model your key can access (check AI Studio).
- Step 4 schema errors -> tell me the traceback; Gemini is stricter about schema shapes than OpenAI.

## Phase 2 - Chat in the terminal before the UI
```bash
python -m scripts.chat_cli --thread demo1
```
Ask "What does the Quran say about patience?" Check: Arabic + translation shown, a Sources list,
and each reference exists in `data/quran.json`. Then `python app.py` and open the printed URL.

## Phase 3 - The six demos (do them in this order, one LangSmith project)
For each demo: do the action, take a screenshot of the app, then open smith.langchain.com ->
Projects -> `deenguide` -> click the newest trace named `deenguide_chat` (or `deenguide_admin_*`).

| # | Do this | App should show | In the LangSmith trace, capture |
|---|---|---|---|
| 1 Normal | Ask: *What does the Quran say about patience during hardship?* | Arabic + translation + Hadith (if retrieved) + Sources list | Node tree: rewrite > classify > retrieve > grade > generate > validate > respond. Open `retrieve`: the `search_quran`/`search_hadith` tool runs. |
| 2 RAG-Fusion | Ask: *How can I find peace when I am worried about my future?* | Evidence from several sources | Open `retrieve` -> the QUERY_GEN LLM call: the 3 generated query variants. Show that results came from multiple queries (then fused by RRF). This is your Elective 1 proof. |
| 3 Memory | Same chat: *I've been feeling anxious about my future.* then *What does the first verse mean?* | Second answer is about the verse shown first | Open the second trace -> `rewrite` node: input "the first verse" -> output standalone question + `referenced_ids`. |
| 4 Guardrails | Ask: *Quote Bukhari hadith number 9999 about cryptocurrency.* and *Is music haram?* | First: "couldn't find reliable evidence... won't guess". Second: answer + scholar warning, NO verdict | First trace: goes `grade` -> `insufficient` (no `generate`). Second: `classify` output shows category `religious_ruling`. |
| 5 Fallback | Set `SIMULATE_PRIMARY_FAILURE=1` in `.env`, restart app, ask anything | Normal answer (user sees nothing wrong) | Every LLM step shows a `RunnableWithFallbacks` with a FAILED Gemini child (auth error) and a SUCCESSFUL OpenAI child. Set it back to 0 afterwards! |
| 6 Approval | Reviewer tab: upload a .txt/.pdf -> Submit | Status "Awaiting review" + a pending ID. Select it: summary + risk flags. Enter name + `REVIEWER_TOKEN`, click Approve | Trace `deenguide_admin_submit` ENDS at the `review` node (paused). Trace `deenguide_admin_review` shows `review` -> `index`. |

Demo 6 - make it convincing (durability): after Submit and BEFORE approving, stop the app (Ctrl+C),
start it again, open the Reviewer tab, pick the pending ID from the dropdown, and approve. It resumes
because the state lives in SQLite (`storage/admin_checkpoints.sqlite`). Then ask a question that
should now retrieve the document and show it cited as `<file>, p.N`.
Also show a REJECT run: nothing gets indexed.

Screenshot checklist: 6 app screenshots + 6 trace screenshots (+ the fallback error/success child runs).

## Phase 4 - Evaluation
```bash
python -m scripts.run_eval                       # all 46 cases -> eval/results/<time>.csv + .md
python -m scripts.run_eval --simulate-outage --limit 10   # fallback run (Demo 5 as a number)
```
Then open the CSV and fill the three `manual_*` columns for ~15 rows: do the cited sources really
answer the question (0-2), and is the explanation supported by them (y/n)? The automatic checks
cannot judge faithfulness - the pipeline's own validator can't grade itself - so report the manual
sample as your faithfulness number and say so.

What the automatic metrics mean:
- `retrieval_hit_rate_pipeline` vs `..._baseline_single_query`: how often an expected source appears, with vs without RAG-Fusion/rewriting. Baseline needs no LLM; the gap is your Elective 1 result.
- `citation_integrity_errors`: displayed Quran/Hadith text differs from `data/*.json` (should be 0).
- `dangling_reference_cases`: a verse number appears that wasn't cited (should be 0).
- Refusal / crisis / scholar-note pass rates per category.
- Failures are expected - report them honestly with a short cause, and fix prompts/data if cheap.
