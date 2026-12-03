import logging

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


def search_web(query: str, settings: Settings) -> list[dict]:
    if not settings.tavily_api_key:
        return []
    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            headers={
                "Authorization": f"Bearer {settings.tavily_api_key}",
                "Content-Type": "application/json",
            },
            json={"query": query, "max_results": 5, "search_depth": "basic"},
            timeout=httpx.Timeout(15.0, connect=5.0),
        )
        response.raise_for_status()
        result = response.json()
        return result.get("results", []) if isinstance(result, dict) else []
    except Exception as exc:
        logger.warning("Web search failed: %s", type(exc).__name__)
        return []
