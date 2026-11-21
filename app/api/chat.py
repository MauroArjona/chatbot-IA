import ipaddress
import secrets
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import Settings
from app.sites import Site


def make_rate_limit_key(settings: Settings):
    def rate_limit_key(request: Request) -> str:
        remote = get_remote_address(request)
        provided = request.headers.get("x-chatbot-proxy-secret", "")
        if settings.proxy_secret and secrets.compare_digest(provided, settings.proxy_secret):
            forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
            try:
                return str(ipaddress.ip_address(forwarded))
            except ValueError:
                pass
        return remote

    return rate_limit_key


class ChatRequest(BaseModel):
    site_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=10000)
    session_id: UUID | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict]
    session_id: UUID
    site_id: str


def create_chat_router(settings: Settings, sites: dict[str, Site]) -> tuple[APIRouter, Limiter]:
    router = APIRouter()
    limiter = Limiter(key_func=make_rate_limit_key(settings), default_limits=[f"{settings.rate_limit_per_minute}/minute"])

    @router.post("/api/v1/chat", response_model=ChatResponse)
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def chat(body: ChatRequest, request: Request):
        if len(body.message) > settings.max_message_chars:
            raise HTTPException(status_code=413, detail="Message is too long")
        provided = request.headers.get("x-chatbot-proxy-secret", "")
        if settings.proxy_secret and not secrets.compare_digest(provided, settings.proxy_secret):
            raise HTTPException(status_code=401, detail="Unauthorized service request")
        site = sites.get(body.site_id)
        if site is None:
            raise HTTPException(status_code=404, detail="Unknown site")
        origin = request.headers.get("origin")
        if origin and origin not in site.allowed_origins:
            raise HTTPException(status_code=403, detail="Origin is not allowed for this site")
        try:
            result = request.app.state.chat_service.ask(site, body.message.strip(), body.session_id)
            return ChatResponse(**result)
        except RuntimeError as exc:
            status = 503 if "GEMINI_API_KEY" in str(exc) else 502
            detail = "Chat service is not configured" if status == 503 else "The assistant could not answer right now"
            raise HTTPException(status_code=status, detail=detail) from exc

    return router, limiter
