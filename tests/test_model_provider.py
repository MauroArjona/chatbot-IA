from types import SimpleNamespace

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
        gemini_api_key="primary-key",
        gemini_fallback_api_key="backup-project-key",
    )

    primary, fallbacks = model_provider.create_chat_models(settings)

    assert primary.options["api_key"] == "primary-key"
    assert fallbacks[0].options["api_key"] == "backup-project-key"
    assert fallbacks[0].options["model"] == "gemini-3.1-flash-lite"


def test_gemini_fallback_reuses_primary_key_when_backup_is_empty(monkeypatch):
    monkeypatch.setattr(
        model_provider,
        "ChatGoogleGenerativeAI",
        lambda **kwargs: SimpleNamespace(options=kwargs),
    )

    primary, fallbacks = model_provider.create_chat_models(
        Settings(gemini_api_key="primary-key")
    )

    assert fallbacks[0].options["api_key"] == primary.options["api_key"]
