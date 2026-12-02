from types import SimpleNamespace

from langchain_core.runnables import RunnableLambda

from app.config import Settings
from app.services import model_provider


def test_gemini_fallback_uses_separate_key_when_configured(monkeypatch):
    def fake_google_model(**kwargs):
        return SimpleNamespace(options=kwargs)

    def fake_openai_model(**kwargs):
        return SimpleNamespace(options=kwargs)

    monkeypatch.setattr(model_provider, "ChatGoogleGenerativeAI", fake_google_model)
    monkeypatch.setattr(model_provider, "ChatOpenAI", fake_openai_model)
    settings = Settings(
        _env_file=None,
        gemini_api_key="primary-key",
        gemini_fallback_api_key="backup-project-key",
        groq_api_key="test-groq",
    )

    primary, fallbacks = model_provider.create_chat_models(settings)

    assert primary.options["api_key"] == "primary-key"
    assert fallbacks[0].options["model"] == "openai/gpt-oss-20b"
    assert fallbacks[0].options["api_key"] == "test-groq"
    assert fallbacks[1].options["api_key"] == "backup-project-key"
    assert fallbacks[1].options["model"] == "gemini-3.1-flash-lite"


def test_gemini_fallback_reuses_primary_key_when_backup_is_empty(monkeypatch):
    monkeypatch.setattr(
        model_provider,
        "ChatGoogleGenerativeAI",
        lambda **kwargs: SimpleNamespace(options=kwargs),
    )
    monkeypatch.setattr(
        model_provider,
        "ChatOpenAI",
        lambda **kwargs: SimpleNamespace(options=kwargs),
    )

    primary, fallbacks = model_provider.create_chat_models(
        Settings(_env_file=None, gemini_api_key="primary-key", groq_api_key="test-groq")
    )

    assert fallbacks[0].options["api_key"] == "test-groq"
    assert fallbacks[1].options["api_key"] == primary.options["api_key"]


def test_provider_fallbacks_continue_in_order_after_an_error():
    attempted = []

    def failing_provider(name):
        def call(_input):
            attempted.append(name)
            raise RuntimeError("provider quota exhausted")

        return RunnableLambda(call)

    def working_provider(_input):
        attempted.append("last_fallback")
        return "fallback answer"

    chain = model_provider.use_fallback(
        failing_provider("gemini"),
        [failing_provider("groq"), failing_provider("gemini-lite"), RunnableLambda(working_provider)],
    )

    assert chain.invoke("question") == "fallback answer"
    assert attempted == ["gemini", "groq", "gemini-lite", "last_fallback"]
