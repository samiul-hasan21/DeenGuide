"""Step-by-step first-run checks. Each step isolates ONE failure source.

    python -m scripts.smoke_test            # all steps
    python -m scripts.smoke_test 3           # just step 3
1 env keys  2 ingest  3 retrieval (no LLM)  4 primary LLM  5 fallback LLM  6 fallback wiring
"""
import os
import sys
import traceback

from deenguide import config


def step1():
    for k in ("GOOGLE_API_KEY", "OPENAI_API_KEY", "LANGSMITH_API_KEY"):
        print(f"  {k}: {'set' if os.getenv(k) else 'MISSING'}")
    print("  LANGSMITH_TRACING:", os.getenv("LANGSMITH_TRACING"), "| project:", os.getenv("LANGSMITH_PROJECT"))


def step2():
    from deenguide.ingest import ingest_all
    print(" ", ingest_all())


def step3():
    from deenguide.retrieval import retrieve
    for col in config.COLLECTIONS:
        docs = retrieve(col, "patience in hardship", 2)
        print(f"  {col}: {[d.metadata['id'] for d in docs] or 'EMPTY'}")


def _probe(model):
    from deenguide.schemas import QuestionAnalysis
    out = model.with_structured_output(QuestionAnalysis).invoke("What does the Quran say about patience?")
    print("  ->", out.category, "|", out.search_query)


def step4():
    from deenguide import llm
    _probe(llm._primary())


def step5():
    from deenguide import llm
    _probe(llm._fallback())


def step6():
    """Primary forced to fail; structured() must still succeed via OpenAI."""
    os.environ["SIMULATE_PRIMARY_FAILURE"] = "1"
    config.SIMULATE_PRIMARY_FAILURE = True
    from deenguide import llm
    from deenguide.schemas import QuestionAnalysis
    llm.structured.cache_clear()
    out = llm.structured(QuestionAnalysis).invoke("What does the Quran say about patience?")
    print("  fallback worked ->", out.category)


STEPS = {1: step1, 2: step2, 3: step3, 4: step4, 5: step5, 6: step6}

if __name__ == "__main__":
    wanted = [int(a) for a in sys.argv[1:]] or list(STEPS)
    for n in wanted:
        print(f"[step {n}] {STEPS[n].__doc__ or STEPS[n].__name__}")
        try:
            STEPS[n]()
            print("  OK")
        except Exception:
            print("  FAILED:\n" + "".join(traceback.format_exc().splitlines(True)[-6:]))
