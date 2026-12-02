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
    )
    fallbacks: list[BaseChatModel] = []
    if settings.groq_api_key:
        fallbacks.append(ChatOpenAI(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            temperature=0.2,
            max_retries=0,
        ))
    # Try another provider before a second Gemini model. This makes quota and
    # provider outages fail over to Groq immediately when it is configured.
    fallbacks.append(ChatGoogleGenerativeAI(
        model=settings.gemini_fallback_model,
        api_key=settings.gemini_fallback_api_key or settings.gemini_api_key,
        temperature=0.2,
        max_retries=0,
    ))
    return primary, fallbacks


def use_fallback(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    if not fallbacks:
        return primary
    return primary.with_fallbacks(fallbacks, exceptions_to_handle=(Exception,))
