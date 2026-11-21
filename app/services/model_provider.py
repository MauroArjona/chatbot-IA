from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from app.config import Settings


def create_chat_models(settings: Settings) -> tuple[BaseChatModel, BaseChatModel | None]:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required for chat")
    primary = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key,
        temperature=0.2,
    )
    fallback = None
    if settings.deepseek_api_key:
        fallback = ChatOpenAI(
            model=settings.deepseek_model,
            api_key=settings.deepseek_api_key,
            base_url="https://api.deepseek.com",
            temperature=0.2,
        )
    return primary, fallback


def use_fallback(primary: BaseChatModel, fallback: BaseChatModel | None):
    if fallback is None:
        return primary
    return primary.with_fallbacks([fallback])
