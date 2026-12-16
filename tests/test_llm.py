import logging
import pytest
from langchain_core.runnables import RunnableLambda, RunnableWithFallbacks

from deenguide import llm


class OpenAIError(Exception):
    """Stands in for openai.OpenAIError ('The api_key client option must be set...')."""


class Fake:
    def __init__(self, name): self.name, self.kwargs = name, None
    def with_structured_output(self, schema, **kw):
        self.kwargs = kw
        return RunnableLambda(lambda x, n=self.name: n)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    llm.structured.cache_clear(); llm._warned.clear()
    for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "FALLBACK_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    yield
    llm.structured.cache_clear()


def raising(exc):
    def f(*a, **k): raise exc
    return f


def test_both_models_available_uses_the_fallback_chain(monkeypatch):
    monkeypatch.setattr(llm, "_primary", lambda: Fake("primary")); monkeypatch.setattr(llm, "_fallback", lambda: Fake("fallback"))
    r = llm.structured(object())
    assert isinstance(r, RunnableWithFallbacks) and r.invoke(1) == "primary"


def test_missing_fallback_key_no_longer_breaks_the_chat(monkeypatch, caplog):
    """The reported bug: ChatOpenAI() without a key raises OpenAIError, which used to kill every request."""
    monkeypatch.setattr(llm, "_primary", lambda: Fake("primary")); monkeypatch.setattr(llm, "_fallback", raising(OpenAIError("api_key must be set")))
    with caplog.at_level(logging.WARNING, logger="deenguide.llm"):
        r1, r2 = llm.structured(object()), llm.structured(object())
    assert not isinstance(r1, RunnableWithFallbacks) and r1.invoke(1) == "primary" == r2.invoke(1)
    warnings = [x for x in caplog.records if "No fallback model available" in x.message]
    assert len(warnings) == 1 and "api_key must be set" in warnings[0].message            # warned once, with the reason


def test_missing_primary_uses_the_fallback_alone(monkeypatch, caplog):
    monkeypatch.setattr(llm, "_primary", raising(ValueError("GOOGLE_API_KEY missing"))); monkeypatch.setattr(llm, "_fallback", lambda: Fake("fallback"))
    with caplog.at_level(logging.WARNING, logger="deenguide.llm"):
        assert llm.structured(object()).invoke(1) == "fallback"
    assert any("primary model is unavailable" in x.message for x in caplog.records)


def test_no_model_at_all_gives_a_clear_error_naming_both_problems(monkeypatch):
    monkeypatch.setattr(llm, "_primary", raising(ValueError("no google key"))); monkeypatch.setattr(llm, "_fallback", raising(OpenAIError("no openai key")))
    with pytest.raises(llm.ModelConfigError) as e:
        llm.structured(object())
    assert "no google key" in str(e.value) and "no openai key" in str(e.value) and "No language model is available" in str(e.value)


def test_openrouter_uses_tool_calling_for_structured_output(monkeypatch):
    fb = Fake("fallback")
    monkeypatch.setenv("FALLBACK_PROVIDER", "openrouter")
    monkeypatch.setattr(llm, "_primary", lambda: Fake("primary")); monkeypatch.setattr(llm, "_fallback", lambda: fb)
    llm.structured(object())
    assert fb.kwargs == {"method": "function_calling"}
    llm.structured.cache_clear(); fb2 = Fake("fallback")
    monkeypatch.setenv("FALLBACK_PROVIDER", "openai"); monkeypatch.setattr(llm, "_fallback", lambda: fb2)
    llm.structured(object())
    assert fb2.kwargs == {}


# ---- the key checks happen BEFORE any client is built, so no OpenAIError can escape
def test_openai_fallback_without_key_raises_a_clear_config_error():
    with pytest.raises(llm.ModelConfigError, match="OPENAI_API_KEY is not set in your .env"):
        llm._fallback()


def test_openrouter_and_google_fallbacks_name_their_own_key(monkeypatch):
    monkeypatch.setenv("FALLBACK_PROVIDER", "openrouter")
    with pytest.raises(llm.ModelConfigError, match="OPENROUTER_API_KEY"):
        llm._fallback()
    monkeypatch.setenv("FALLBACK_PROVIDER", "google")
    with pytest.raises(llm.ModelConfigError, match="GOOGLE_API_KEY or GEMINI_API_KEY"):
        llm._fallback()


def test_primary_without_a_google_key_raises_a_clear_config_error(monkeypatch):
    import sys, types
    mod = types.ModuleType("langchain_google_genai"); mod.ChatGoogleGenerativeAI = object
    monkeypatch.setitem(sys.modules, "langchain_google_genai", mod)
    monkeypatch.setattr(llm.config, "SIMULATE_PRIMARY_FAILURE", False)
    with pytest.raises(llm.ModelConfigError, match="GOOGLE_API_KEY or GEMINI_API_KEY"):
        llm._primary()


def test_provider_selection(monkeypatch):
    assert llm.fallback_provider() == "openai"
    monkeypatch.setenv("FALLBACK_PROVIDER", " OpenRouter ")
    assert llm.fallback_provider() == "openrouter"
    monkeypatch.setattr(llm.config, "FALLBACK_PROVIDER", "google", raising=False)      # a value in config.py wins
    assert llm.fallback_provider() == "google"


def test_the_error_message_never_contains_a_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-value")
    monkeypatch.setattr(llm, "_primary", raising(ValueError("no google key")))
    monkeypatch.setattr(llm, "_fallback", raising(llm.ModelConfigError("OPENROUTER_API_KEY is not set in your .env file")))
    with pytest.raises(llm.ModelConfigError) as e:
        llm.structured(object())
    assert "sk-secret-value" not in str(e.value)
