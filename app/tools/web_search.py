import logging

from app.config import Settings

logger = logging.getLogger(__name__)


def search_web(query: str, settings: Settings) -> list[dict]:
    if not settings.tavily_api_key:
        return []
    try:
        from langchain_tavily import TavilySearch

        result = TavilySearch(max_results=5, tavily_api_key=settings.tavily_api_key).invoke({"query": query})
        if isinstance(result, dict):
            return result.get("results", [])
        return result if isinstance(result, list) else []
    except Exception as exc:
        logger.warning("Web search failed: %s", type(exc).__name__)
        return []
