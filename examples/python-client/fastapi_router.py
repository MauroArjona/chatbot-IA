"""Example public route for a Python/FastAPI website backend.

Mount this router in the website backend, not in the chatbot service. Keep
CHATBOT_API_KEY in the website server's secret settings; never send it to the
browser. Add the website's own per-IP rate limit to this public route.
"""

import os

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


class VisitorChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@router.post("/api/chat")
async def chat_from_website(body: VisitorChatRequest):
    """Called by the website's browser UI; credentials remain server-side."""
    service_url = os.getenv("CHATBOT_SERVICE_URL", "").rstrip("/")
    api_key = os.getenv("CHATBOT_API_KEY", "")
    if not service_url or not api_key:
        raise HTTPException(status_code=503, detail="Chat service is not configured")

    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                f"{service_url}/api/v1/chat",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"message": body.message.strip()},
            )
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Chat service timed out") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Chat service unavailable") from exc
