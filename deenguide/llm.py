"""LangChain model layer: Gemini primary -> OpenAI fallback, same schema (Requirement 2).
LangSmith tracing is automatic once LANGSMITH_TRACING=true and LANGSMITH_API_KEY are set."""
from functools import lru_cache
from . import config


def _primary():
    from langchain_google_genai import ChatGoogleGenerativeAI
    if config.SIMULATE_PRIMARY_FAILURE:  # Demo 5: force an outage
        return ChatGoogleGenerativeAI(
            model=config.PRIMARY_MODEL, google_api_key="invalid-simulated-outage",
            max_retries=0, timeout=10)
    return ChatGoogleGenerativeAI(
        model=config.PRIMARY_MODEL, temperature=0, max_retries=1, timeout=30)


def _fallback():
    if config.FALLBACK_PROVIDER == "openrouter":
        import os
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=config.FALLBACK_MODEL, temperature=0, timeout=30, max_retries=1,
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1")
    if config.FALLBACK_PROVIDER == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=config.FALLBACK_MODEL, temperature=0, max_retries=1, timeout=30)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=config.FALLBACK_MODEL, temperature=0, timeout=30, max_retries=1)



@lru_cache(maxsize=None)
def structured(schema):
    primary = _primary().with_structured_output(schema)
    if config.FALLBACK_PROVIDER == "openrouter":
        fallback = _fallback().with_structured_output(schema, method="function_calling")
    else:
        fallback = _fallback().with_structured_output(schema)
    return primary.with_fallbacks([fallback])
