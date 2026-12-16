"""LangChain model layer: a primary model with an OPTIONAL fallback, same output schema (Requirement 2).

Both models are optional individually:
  - fallback missing/unconfigured -> the primary is used alone (a warning is printed once)
  - primary missing/unconfigured  -> the fallback is used alone
  - neither                       -> ModelConfigError with a clear message (shown in the chat)
LangSmith tracing is automatic once LANGSMITH_TRACING=true and LANGSMITH_API_KEY are set."""
import logging
import os
from functools import lru_cache

from . import config

log = logging.getLogger("deenguide.llm")
_warned: set[str] = set()


class ModelConfigError(RuntimeError):
    """No usable language model is configured (for example a key is missing in .env)."""


def fallback_provider() -> str:
    """openai (default) | google | openrouter"""
    return (getattr(config, "FALLBACK_PROVIDER", None) or os.getenv("FALLBACK_PROVIDER") or "openai").strip().lower()


def _need_key(*names: str) -> str:
    for n in names:
        if os.getenv(n):
            return os.getenv(n)
    raise ModelConfigError(f"{' or '.join(names)} is not set in your .env file")


def _primary():
    from langchain_google_genai import ChatGoogleGenerativeAI
    if config.SIMULATE_PRIMARY_FAILURE:  # Demo 5: force an outage
        return ChatGoogleGenerativeAI(
            model=config.PRIMARY_MODEL, google_api_key="invalid-simulated-outage", max_retries=0, timeout=10)
    _need_key("GOOGLE_API_KEY", "GEMINI_API_KEY")
    return ChatGoogleGenerativeAI(model=config.PRIMARY_MODEL, temperature=0, max_retries=1, timeout=30)


def _fallback():
    provider = fallback_provider()
    if provider == "google":
        key = _need_key("GOOGLE_API_KEY", "GEMINI_API_KEY")
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=config.FALLBACK_MODEL, temperature=0, max_retries=1, timeout=30,
                                      google_api_key=key)
    if provider == "openrouter":
        key = _need_key("OPENROUTER_API_KEY")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=config.FALLBACK_MODEL, temperature=0, timeout=30, max_retries=1,
                          api_key=key, base_url="https://openrouter.ai/api/v1")
    _need_key("OPENAI_API_KEY")                       # check BEFORE building the client (it would raise OpenAIError)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=config.FALLBACK_MODEL, temperature=0, timeout=30, max_retries=1)


def _warn(message: str) -> None:
    if message not in _warned:
        _warned.add(message)
        log.warning(message)


def _bind(model, schema):
    # OpenRouter serves many models; the tool-calling method works with most of them
    if fallback_provider() == "openrouter":
        return model.with_structured_output(schema, method="function_calling")
    return model.with_structured_output(schema)


@lru_cache(maxsize=None)
def structured(schema):
    """Runnable returning a validated `schema` instance; uses the fallback if the primary fails."""
    primary = fallback = None
    problems = []
    try:
        primary = _primary().with_structured_output(schema)
    except Exception as e:
        problems.append(f"primary model ({config.PRIMARY_MODEL}): {e}")
    try:
        fallback = _bind(_fallback(), schema)
    except Exception as e:
        problems.append(f"fallback model ({fallback_provider()}): {e}")
    if primary is not None and fallback is not None:
        return primary.with_fallbacks([fallback])
    if primary is not None:
        _warn("No fallback model available (" + problems[-1] + "). Continuing with the primary model only.")
        return primary
    if fallback is not None:
        _warn("The primary model is unavailable (" + problems[0] + "). Using the fallback model only.")
        return fallback
    raise ModelConfigError("No language model is available. " + " | ".join(problems))
