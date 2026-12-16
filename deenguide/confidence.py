"""A transparent, rule-based confidence estimate for an answer. It is NOT a probability: it summarises how much
independent evidence supports the answer, and every point of the score has a plain-language reason."""


def _clamp(x, lo=0.0, hi=1.0):
    try:
        return max(lo, min(hi, float(x)))
    except (TypeError, ValueError):
        return lo


def level(score: float) -> str:
    return "High" if score >= 75 else "Medium" if score >= 50 else "Low"


def assess(evidence: list[dict], *, classifier_conf=1.0, answer_conf=0.8, retried_search=False,
           regenerated=False, withheld=False, hybrid=True) -> dict:
    if not evidence:
        return {"score": 0, "level": "Low", "reasons": ["No supporting source was found."]}
    reasons, score, n = [], 40.0, len(evidence)
    traces = [e.get("trace") or {} for e in evidence]

    searched = [t for t in traces if t.get("methods")]
    if hybrid and searched:
        both = sum(1 for t in searched if {"vector", "keyword"} <= set(t["methods"]))
        score += 25 * both / len(searched)
        reasons.append(f"{both} of {len(searched)} sources were found by both keyword and meaning search.")
    elif searched:
        score += 12.5
        reasons.append("Meaning search found the sources (keyword search was off).")
    else:
        score += 12.5

    asked = [t for t in traces if t.get("queries")]
    if asked:
        support = sum(min(1.0, t.get("found_by", 0) / t["queries"]) for t in asked) / len(asked)
        score += 15 * support
        reasons.append(f"On average each source matched {round(100 * support)}% of the search phrasings.")

    score += 10
    reasons.append("The sources passed the relevance check.")
    if n >= 2:
        score += 5
        reasons.append(f"{n} sources support the answer.")
    score += 5 * _clamp(classifier_conf) + 5 * _clamp(answer_conf)

    if retried_search:
        score -= 10
        reasons.append("A wider search was needed to find enough evidence (lower confidence).")
    if regenerated:
        score -= 10
        reasons.append("The first draft failed the safety check and was rewritten (lower confidence).")
    if withheld:
        score -= 30
        reasons.append("The explanation was withheld because it could not be fully supported.")
    score = round(max(0.0, min(100.0, score)))
    return {"score": score, "level": level(score), "reasons": reasons}
