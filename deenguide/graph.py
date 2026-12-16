"""Main chat workflow (Requirement 7).

rewrite -> classify -> [crisis | retrieve(RAG-Fusion) -> grade -> (broaden | generate | insufficient)]
        -> validate -> respond
Memory (Requirement 4): `messages` + `last_refs` are persisted per thread_id by the checkpointer.
"""
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from . import config, confidence, guardrails, hybrid, llm, prompts, render, stories, suggestions
from .filters import HADITH_COLLECTIONS, describe, is_restricted, normalize_filters
from .retrieval import TOOLS, reciprocal_rank_fusion
from .schemas import (ChatReply, FinalAnswer, QueryVariants, QuestionAnalysis, RetrievalGrade,
                      RewriteResult, SafetyCheck)

COLLECTION_ROUTES = {
    "quran": ["quran", "reference_docs"],
    "hadith": ["hadith", "reference_docs"],
    "emotional_support": ["quran", "hadith", "reference_docs"],
    "general_knowledge": ["quran", "hadith", "reference_docs"],
    "religious_ruling": ["quran", "hadith", "reference_docs"],
    "chitchat": [],                       # never searched: small talk is answered directly
}


class GraphState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    question: str
    standalone_question: str
    analysis: dict
    flags: dict
    evidence: list[dict]
    preloaded_ids: list[str]
    sufficient: bool
    retries: int
    answer: dict
    notes: list[str]
    final_text: str
    last_refs: list[dict]       # evidence shown last turn, in display order (memory)
    shown: list[dict]           # evidence displayed THIS turn (empty on refusal/crisis)
    filters: dict               # UI source filters for THIS turn
    smalltalk: str              # kind of small talk detected by rules ('' if none)
    story: str                  # story id (or '_index') when the user asked for a story
    search_info: dict           # queries run, candidates examined (for transparency)
    validation: dict            # did the safety check force a rewrite / withhold?
    confidence: dict            # {score, level, reasons}
    suggestions: list           # contextual follow-up questions
    transparency: bool          # show the 'how this answer was found' block


def _evidence_block(evs: list[dict]) -> str:
    return "\n\n".join(f"[{e['id']}] ({e['citation']})\n{e['text']}" for e in evs)


def _asked(state) -> list[str]:
    return [str(m.content) for m in state.get("messages", []) if getattr(m, "type", "") == "human"]


def _history(messages) -> str:
    return "\n".join(
        f"{'User' if m.type == 'human' else 'Assistant'}: {str(m.content)[:400]}"
        for m in messages[-7:-1])


# ---------------------------------------------------------------- nodes
def rewrite_node(state: GraphState) -> dict:
    q = state["question"]
    reset = {"retries": 0, "evidence": [], "preloaded_ids": [], "notes": [],
             "answer": {}, "sufficient": False, "final_text": "", "shown": [], "smalltalk": "", "story": "",
             "search_info": {}, "validation": {}, "confidence": {}, "suggestions": []}
    kind = guardrails.smalltalk_kind(q)
    if kind:                                       # greetings/thanks: no LLM, no retrieval
        return {**reset, "standalone_question": q, "smalltalk": kind}
    sid = stories.match_question(q) or (stories.INDEX_ID if stories.is_list_request(q) else "")
    if sid:                                        # "tell me the story of Yusuf": answered from the curated story
        return {**reset, "standalone_question": q, "story": sid}
    prior = state.get("last_refs") or []
    if len(state["messages"]) <= 1:
        return {**reset, "standalone_question": q}
    last_refs = "\n".join(f"{i}. [{e['id']}] {e['citation']}" for i, e in enumerate(prior, 1)) or "none"
    res = (prompts.REWRITE | llm.structured(RewriteResult)).invoke(
        {"history": _history(state["messages"]), "question": q, "last_refs": last_refs})
    by_id = {e["id"]: e for e in prior}
    pre = [{**by_id[i], "trace": {"methods": ["previous answer"], "found_by": 0, "queries": 0, "rank": 0}}
           for i in res.referenced_ids if i in by_id]
    return {**reset, "standalone_question": res.standalone_question or q,
            "evidence": pre, "preloaded_ids": [e["id"] for e in pre]}


def classify_node(state: GraphState) -> dict:
    q = state["standalone_question"]
    flags = guardrails.rule_flags(state["question"] + " " + q)
    analysis = (prompts.CLASSIFY | llm.structured(QuestionAnalysis)).invoke({"question": q}).model_dump()
    if flags["ruling"]:
        analysis["category"], analysis["requires_human_review"] = "religious_ruling", True
    return {"analysis": analysis, "flags": flags}


def route_after_rewrite(state: GraphState) -> str:
    if state.get("smalltalk"):
        return "chitchat"
    return "story" if state.get("story") else "classify"


def story_node(state: GraphState) -> dict:
    """Direct, reliable answer for story requests: the curated summary + key verses/hadith with exact references."""
    sid = state["story"]
    if sid == stories.INDEX_ID:
        return {"final_text": stories.index_markdown(), "suggestions": suggestions.starters(_asked(state))}
    st = stories.get(sid)
    evs = render.sort_evidence(stories.evidence_for(st))
    extras = [f"📖 Read the full story, with every passage, in the **Stories** tab: *{st['title']}*."]
    if stories.long_hadith_titles(st):
        extras.append("Also read: " + ", ".join(stories.long_hadith_titles(st)) + " (long; full text in the Stories tab).")
    extras.append("The summary above was written for DeenGuide from the sources shown; the verses and hadith are the sources.")
    text = render.render_answer(f"### 📖 {st['title']}\n\n{st['summary']}", evs, [], extras)
    return {"final_text": text, "shown": evs, "last_refs": evs or state.get("last_refs", []),
            "suggestions": suggestions.for_story(st, _asked(state))}


def route_after_classify(state: GraphState) -> str:
    if state["flags"]["crisis"]:
        return "crisis"
    return "chitchat" if state["analysis"]["category"] == "chitchat" else "retrieve"


def chitchat_node(state: GraphState) -> dict:
    """Answer small talk directly. Rule-detected kinds use fixed replies (instant, no model call);
    other casual messages go to a small, citation-free chat prompt. Evidence memory is untouched."""
    kind = state.get("smalltalk")
    if kind:
        return {"final_text": guardrails.SMALLTALK_REPLIES[kind], "suggestions": suggestions.starters(_asked(state))}
    try:
        reply = (prompts.CHITCHAT | llm.structured(ChatReply)).invoke(
            {"history": _history(state["messages"]), "question": state["question"]}).reply.strip()
    except Exception:                              # never fail a hello because a model is down
        reply = ""
    return {"final_text": reply or guardrails.SMALLTALK_REPLIES["about"], "suggestions": suggestions.starters(_asked(state))}


def crisis_node(state: GraphState) -> dict:
    return {"final_text": guardrails.CRISIS_REPLY}


def retrieve_node(state: GraphState) -> dict:
    """RAG-Fusion: LLM query variants -> per-collection retrieval -> Reciprocal Rank Fusion.
    Only collections enabled in the UI filters are searched."""
    a, q, retries = state["analysis"], state["standalone_question"], state.get("retries", 0)
    filters = normalize_filters(state.get("filters"))
    merged = {e["id"]: e for e in state.get("evidence", []) if e["id"] in state.get("preloaded_ids", [])}
    cols = [c for c in COLLECTION_ROUTES[a["category"]] if c in filters["sources"]]
    if not cols:                                   # nothing allowed to search: skip the LLM calls too
        return {"evidence": list(merged.values())}
    n = 3 + 2 * retries
    variants = (prompts.QUERY_GEN | llm.structured(QueryVariants)).invoke({"question": q, "n": n}).queries
    queries = list(dict.fromkeys([q, a["search_query"], *variants]))
    k = config.RETRIEVAL_K * (1 + retries)
    candidates = 0
    for col in cols:
        extra = {}
        if col == "hadith" and len(filters["hadith_collections"]) < len(HADITH_COLLECTIONS):
            extra = {"collections": filters["hadith_collections"]}
        rankings = [TOOLS[col].invoke({"query": qq, "k": k, **extra}) for qq in queries]
        seen: dict[str, dict] = {}                  # how often, and by which method, each source was found
        for ranking in rankings:
            for e in ranking:
                st = seen.setdefault(e["id"], {"found_by": 0, "methods": set()})
                st["found_by"] += 1
                st["methods"] |= set((e.get("trace") or {}).get("methods", []))
        fused = reciprocal_rank_fusion(rankings)
        candidates += len(fused)
        for pos, e in enumerate(fused[:config.EVIDENCE_PER_COLLECTION * (1 + retries)], 1):
            st = seen[e["id"]]
            merged.setdefault(e["id"], {**e, "trace": {"methods": sorted(st["methods"]), "found_by": st["found_by"],
                                                      "queries": len(queries), "rank": pos, "collection": col}})
    return {"evidence": list(merged.values()),
            "search_info": {"queries": queries, "candidates": candidates, "retried": retries > 0,
                            "hybrid": hybrid.enabled()}}


def grade_node(state: GraphState) -> dict:
    evs = state["evidence"]
    if not evs:
        return {"sufficient": False}
    g = (prompts.GRADE | llm.structured(RetrievalGrade)).invoke(
        {"question": state["standalone_question"], "evidence": _evidence_block(evs)})
    keep = set(g.relevant_ids) | set(state.get("preloaded_ids", []))
    kept = [e for e in evs if e["id"] in keep]
    return {"evidence": kept, "sufficient": bool(g.sufficient and kept)}


def route_after_grade(state: GraphState) -> str:
    if state["sufficient"]:
        return "generate"
    return "broaden" if state.get("retries", 0) < config.MAX_RETRIEVAL_RETRIES else "insufficient"


def broaden_node(state: GraphState) -> dict:
    return {"retries": state.get("retries", 0) + 1}


def generate_node(state: GraphState) -> dict:
    ans = (prompts.GENERATE | llm.structured(FinalAnswer)).invoke({
        "question": state["standalone_question"], "category": state["analysis"]["category"],
        "evidence": _evidence_block(state["evidence"]), "feedback": ""})
    return {"answer": ans.model_dump()}


def _problems(explanation: str, evs: list[dict]) -> list[str]:
    """Why an explanation is not safe to show (empty list = fine)."""
    problems = []
    bad = guardrails.find_unsupported_refs(explanation, evs)
    if bad:
        problems.append(f"it mentions verse numbers that are not in the evidence: {bad}")
    safety = (prompts.SAFETY | llm.structured(SafetyCheck)).invoke(
        {"evidence": _evidence_block(evs), "answer": explanation})
    if safety.has_unsupported_claims:
        problems.append("it contains claims not supported by the evidence: "
                        + "; ".join(safety.issues or ["unspecified"]))
    return problems


def validate_node(state: GraphState) -> dict:
    """Citation + safety validation. One regeneration attempt with feedback before giving up."""
    ans, evs, notes = state["answer"], state["evidence"], []
    problems = _problems(ans["explanation"], evs)
    regenerated = bool(problems)
    if problems:                                   # retry once, telling the model what was wrong
        print("[validator] attempt 1 rejected:", "; ".join(problems))
        feedback = ("Your previous explanation was rejected because " + "; ".join(problems) +
                    ". Rewrite it using ONLY the evidence, without any verse or hadith numbers.")
        retry = (prompts.GENERATE | llm.structured(FinalAnswer)).invoke({
            "question": state["standalone_question"], "category": state["analysis"]["category"],
            "evidence": _evidence_block(evs), "feedback": feedback})
        ans = retry.model_dump()
        problems = _problems(ans["explanation"], evs)
        if problems:
            print("[validator] attempt 2 rejected:", "; ".join(problems))
    ids = guardrails.resolve_ids(ans["used_evidence_ids"], evs)
    # If the model returned no usable IDs, show the evidence that already passed relevance grading.
    cited = render.sort_evidence(guardrails.hydrate_citations(ids, evs) or evs)
    explanation = ans["explanation"]
    if problems:
        # Never show unverified prose: fall back to showing verified evidence only.
        explanation = ("I found the following verified sources, but I could not produce an "
                       "explanation I can fully support from them.")
        notes.append("Explanation withheld by the safety validator.")
    if state["analysis"]["requires_human_review"]:
        notes.append(guardrails.SCHOLAR_NOTE)
    if ans.get("safety_note"):
        notes.append(ans["safety_note"])
    return {"answer": {**ans, "explanation": explanation}, "evidence": cited, "notes": notes,
            "validation": {"regenerated": regenerated, "withheld": bool(problems)}}


def respond_node(state: GraphState) -> dict:
    evs, info = state["evidence"], state.get("search_info", {})
    found = stories.stories_for_evidence(evs)
    extras = [f"📖 More in the **Stories** tab: {', '.join(x['title'] for x in found[:3])}."] if found else []
    v = state.get("validation", {})
    conf = confidence.assess(evs, classifier_conf=state["analysis"].get("confidence", 1.0),
                             answer_conf=state["answer"].get("confidence", 0.8),
                             retried_search=bool(info.get("retried")), regenerated=bool(v.get("regenerated")),
                             withheld=bool(v.get("withheld")), hybrid=bool(info.get("hybrid", True)))
    text = render.render_answer(state["answer"]["explanation"], evs, state["notes"], extras)
    if state.get("transparency", True):
        text += "\n\n" + render.render_transparency(conf, info, evs)
    return {"final_text": text, "last_refs": evs, "shown": evs, "confidence": conf,
            "suggestions": suggestions.suggest(state["analysis"]["category"], evs, found, _asked(state))}


def insufficient_node(state: GraphState) -> dict:
    text = guardrails.NO_EVIDENCE_REPLY
    info = state.get("search_info", {})
    f = normalize_filters(state.get("filters"))
    if is_restricted(f):
        text += (f"\n\nNote: your source filter currently searches only {describe(f)}. "
                 "Relevant material may exist in the sources you turned off.")
    if state["analysis"]["requires_human_review"]:
        text += "\n\n⚠️ " + guardrails.SCHOLAR_NOTE
    conf = {"score": 0, "level": "Low", "reasons": ["No source was judged relevant to your question."]}
    if state.get("transparency", True) and info:
        text += "\n\n" + render.render_transparency(conf, info, [])
    return {"final_text": text, "confidence": conf, "suggestions": suggestions.starters(_asked(state))}


def finish_node(state: GraphState) -> dict:
    return {"messages": [AIMessage(state["final_text"])]}


def build_chat_graph(checkpointer):
    g = StateGraph(GraphState)
    for name, fn in [("rewrite", rewrite_node), ("classify", classify_node),
                     ("crisis", crisis_node), ("chitchat", chitchat_node), ("story", story_node), ("retrieve", retrieve_node),
                     ("grade", grade_node), ("broaden", broaden_node),
                     ("generate", generate_node), ("validate", validate_node),
                     ("respond", respond_node), ("insufficient", insufficient_node),
                     ("finish", finish_node)]:
        g.add_node(name, fn)
    g.add_edge(START, "rewrite")
    g.add_conditional_edges("rewrite", route_after_rewrite,
                            {"chitchat": "chitchat", "story": "story", "classify": "classify"})
    g.add_conditional_edges("classify", route_after_classify,
                            {"crisis": "crisis", "chitchat": "chitchat", "retrieve": "retrieve"})
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", route_after_grade,
                            {"generate": "generate", "broaden": "broaden", "insufficient": "insufficient"})
    g.add_edge("broaden", "retrieve")
    g.add_edge("generate", "validate")
    g.add_edge("validate", "respond")
    for end in ("respond", "insufficient", "crisis", "chitchat", "story"):
        g.add_edge(end, "finish")
    g.add_edge("finish", END)
    return g.compile(checkpointer=checkpointer)
