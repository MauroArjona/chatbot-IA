from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from app.config import Settings


def create_chat_models(settings: Settings) -> tuple[BaseChatModel, list[BaseChatModel]]:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required for chat")
    primary = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key,
        temperature=0.2,
        max_retries=0,
        request_timeout=12.0,
    )
    fallbacks: list[BaseChatModel] = []
    # Try a different Gemini model first; if Google is still unavailable,
    # continue to the independent Groq provider.
    fallbacks.append(ChatGoogleGenerativeAI(
        model=settings.gemini_fallback_model,
        api_key=settings.gemini_fallback_api_key or settings.gemini_api_key,
        temperature=0.2,
        max_retries=0,
        request_timeout=12.0,
    ))
    if settings.groq_api_key:
        fallbacks.append(ChatOpenAI(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            temperature=0.2,
            max_retries=0,
            timeout=12.0,
        ))
    return primary, fallbacks


def use_fallback(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    if not fallbacks:
        return primary
    return primary.with_fallbacks(fallbacks, exceptions_to_handle=(Exception,))
