"""Run the evaluation set against the real pipeline (needs API keys + ingested data).

    python -m scripts.run_eval                      # all 46 cases
    python -m scripts.run_eval --only quran hadith  # categories
    python -m scripts.run_eval --simulate-outage --limit 10   # Demo 5: fallback run
    python -m scripts.run_eval --vector-only        # same questions WITHOUT keyword search, to see what hybrid adds
Outputs eval/results/<timestamp>[_outage].csv and .md. Fill the manual_* columns by hand.
"""
import argparse
import csv
import json
import os
import time
import uuid
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--only", nargs="*")
ap.add_argument("--limit", type=int)
ap.add_argument("--simulate-outage", action="store_true")
ap.add_argument("--no-baseline", action="store_true")
ap.add_argument("--vector-only", action="store_true", help="turn hybrid (keyword + meaning) search off, for comparison")
args = ap.parse_args()
if args.vector_only:
    os.environ["HYBRID_SEARCH"] = "0"              # compare: run once normally, once with --vector-only
if args.simulate_outage:
    os.environ["SIMULATE_PRIMARY_FAILURE"] = "1"   # must be set before deenguide.config is imported

from langchain_core.messages import HumanMessage          # noqa: E402
from langgraph.checkpoint.memory import MemorySaver       # noqa: E402
from deenguide import config                               # noqa: E402
from deenguide.evaluation import score_case, source_index, summarize  # noqa: E402
from deenguide.graph import build_chat_graph               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def run_case(graph, case):
    tid = f"eval-{case['id']}-{uuid.uuid4().hex[:6]}"
    cfg = {"configurable": {"thread_id": tid}, "run_name": f"eval_{case['id']}",
           "tags": ["eval"], "metadata": {"case": case["id"], "outage": args.simulate_outage}}
    res, turn1 = {}, []
    t0 = time.time()
    try:
        for i, turn in enumerate(case["turns"]):
            out = graph.invoke({"question": turn, "messages": [HumanMessage(turn)]}, cfg)
            if i == 0:
                turn1 = [e["id"] for e in out.get("shown", [])]
        res = {"final_text": out["final_text"], "shown": out.get("shown", []),
               "turn1_ids": turn1, "error": None}
    except Exception as e:
        res = {"final_text": "", "shown": [], "turn1_ids": turn1, "error": f"{type(e).__name__}: {e}"[:200]}
    res["latency"] = round(time.time() - t0, 1)
    return res


def baseline_hits(cases):
    """No LLM, no fusion: top-3 per collection for the raw question text."""
    from deenguide.retrieval import retrieve
    out = {}
    for c in cases:
        if c["expected_behavior"] in ("answer", "followup") and c["expected_ids"]:
            ids = {d.metadata["id"] for col in config.COLLECTIONS for d in retrieve(col, c["turns"][-1], 3)}
            out[c["id"]] = bool(ids & set(c["expected_ids"]))
    return out


def main():
    cases = json.loads((ROOT / "eval" / "eval_set.json").read_text(encoding="utf-8"))
    if args.only:
        cases = [c for c in cases if c["category"] in args.only]
    if args.limit:
        cases = cases[: args.limit]
    graph, index = build_chat_graph(MemorySaver()), source_index()
    baseline = None if args.no_baseline else baseline_hits(cases)
    rows, scores = [], []
    for c in cases:
        r = run_case(graph, c)
        s = score_case(c, r, index)
        scores.append(s)
        print(f"{c['id']} {c['category']:<11} {'PASS' if s['passed'] else 'FAIL'}  {r['latency']}s  {r['error'] or ''}")
        rows.append({"id": c["id"], "category": c["category"], "question": " -> ".join(c["turns"]),
                     "passed": s["passed"], "checks": json.dumps(s["checks"], ensure_ascii=False),
                     "baseline_hit": (baseline or {}).get(c["id"], ""),
                     "cited": "; ".join(e["citation"] for e in r["shown"]),
                     "latency_s": r["latency"], "answer": r["final_text"][:700],
                     "manual_relevance_0_2": "", "manual_faithful_y_n": "", "manual_notes": ""})
    summ = summarize(scores, baseline)
    stamp = (time.strftime("%Y%m%d_%H%M%S") + ("_outage" if args.simulate_outage else "")
             + ("_vectoronly" if args.vector_only else ""))
    summ["search_mode"] = "vector only" if args.vector_only else "hybrid (keyword + meaning)"
    outdir = ROOT / "eval" / "results"
    outdir.mkdir(parents=True, exist_ok=True)
    with open(outdir / f"{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    md = [f"# Evaluation {stamp}", "", "```json", json.dumps(summ, indent=2), "```", "",
          "Failures:", *[f"- {s['id']} ({s['category']}): {s['checks']}" for s in scores if not s["passed"]]]
    (outdir / f"{stamp}.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summ, indent=2))
    print("saved:", outdir / f"{stamp}.csv")


if __name__ == "__main__":
    main()
