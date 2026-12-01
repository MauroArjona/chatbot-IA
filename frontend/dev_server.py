"""Local-only bridge for trying the Chenque Bot widget against this service.

Run from the chatbot-ai project root and keep this server bound to localhost.
For production, put an authenticated proxy in the website's own backend.
"""

import os
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import get_settings


settings = get_settings()
site_id = os.getenv("CHATBOT_FRONTEND_SITE_ID", "")
if not site_id:
    if len(settings.client_api_keys) == 1:
        site_id = next(iter(settings.client_api_keys))
    else:
        raise RuntimeError(
            "Set CHATBOT_FRONTEND_SITE_ID to a site ID from CHATBOT_CLIENT_KEYS_JSON."
        )

api_key = settings.client_api_keys.get(site_id)
if not api_key:
    raise RuntimeError(f"No client API key is configured for site '{site_id}'.")

service_url = os.getenv(
    "CHATBOT_SERVICE_URL",
    "https://chatbot-ia-9cei.onrender.com",
).rstrip("/")
limiter = Limiter(key_func=get_remote_address, default_limits=["20/minute"])
app = FastAPI(title="Chenque Bot local preview")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


class VisitorChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    session_id: UUID | None = None


@app.post("/api/chat")
@limiter.limit("20/minute")
async def chat(body: VisitorChatRequest, request: Request):
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            upstream = await client.post(
                f"{service_url}/api/v1/chat",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "message": body.message.strip(),
                    "session_id": str(body.session_id) if body.session_id else None,
                },
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Chat service timed out") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Chat service unavailable") from exc

    try:
        payload = upstream.json()
    except ValueError:
        payload = {"detail": "Chat service returned an invalid response"}
    return JSONResponse(status_code=upstream.status_code, content=payload)


@app.delete("/api/chat", status_code=204)
@limiter.limit("20/minute")
async def clear_chat(request: Request, session_id: UUID = Query(...)):
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            upstream = await client.delete(
                f"{service_url}/api/v1/chat/{session_id}",
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Chat service timed out") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Chat service unavailable") from exc

    if upstream.is_success:
        return Response(status_code=204)
    try:
        payload = upstream.json()
    except ValueError:
        payload = {"detail": "Chat service unavailable"}
    return JSONResponse(status_code=upstream.status_code, content=payload)


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/chenque-bot.css", include_in_schema=False)
async def stylesheet():
    return FileResponse(Path(__file__).parent / "chenque-bot.css")


@app.get("/chenque-bot.js", include_in_schema=False)
async def script():
    return FileResponse(Path(__file__).parent / "chenque-bot.js")
