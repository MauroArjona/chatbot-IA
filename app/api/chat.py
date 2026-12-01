import secrets
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import Settings
from app.sites import Site

PUBLIC_WIDGET_ORIGIN = "https://chatbot-ia-9cei.onrender.com"


def make_rate_limit_key(settings: Settings):
    def rate_limit_key(request: Request) -> str:
        scheme, _, provided = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer" and provided:
            for site_id, expected in settings.client_api_keys.items():
                if expected and secrets.compare_digest(provided, expected):
                    return f"site:{site_id}"
        return get_remote_address(request)

    return rate_limit_key


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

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

        if not settings.client_api_keys:
            raise HTTPException(status_code=503, detail="No chatbot clients are configured")
        scheme, _, provided = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not provided:
            raise HTTPException(status_code=401, detail="Unauthorized service request")

        site_id = next((
            configured_site_id
            for configured_site_id, expected in settings.client_api_keys.items()
            if expected and secrets.compare_digest(provided, expected)
        ), None)
        if site_id is None:
            raise HTTPException(status_code=401, detail="Unauthorized service request")

        site = sites.get(site_id)
        if site is None:
            raise HTTPException(status_code=503, detail="Authorized client is mapped to an unknown site")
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

    @router.delete("/api/v1/chat/{session_id}", status_code=204)
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def clear_chat(session_id: UUID, request: Request):
        if not settings.client_api_keys:
            raise HTTPException(status_code=503, detail="No chatbot clients are configured")
        scheme, _, provided = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not provided:
            raise HTTPException(status_code=401, detail="Unauthorized service request")
        site_id = next((
            configured_site_id
            for configured_site_id, expected in settings.client_api_keys.items()
            if expected and secrets.compare_digest(provided, expected)
        ), None)
        if site_id is None:
            raise HTTPException(status_code=401, detail="Unauthorized service request")
        site = sites.get(site_id)
        if site is None:
            raise HTTPException(status_code=503, detail="Authorized client is mapped to an unknown site")
        request.app.state.chat_service.clear_session(site, session_id)
        return Response(status_code=204)

    @router.post("/api/v1/public/chat", response_model=ChatResponse)
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def public_chat(body: ChatRequest, request: Request):
        """Unauthenticated browser endpoint for the public Sur en Precios widget."""
        site = sites.get("sur-en-precios")
        if site is None:
            raise HTTPException(status_code=503, detail="Public chat site is not configured")
        origin = request.headers.get("origin")
        if not origin or (
            origin not in site.allowed_origins and origin != PUBLIC_WIDGET_ORIGIN
        ):
            raise HTTPException(status_code=403, detail="Origin is not allowed for public chat")
        if len(body.message) > settings.max_message_chars:
            raise HTTPException(status_code=413, detail="Message is too long")
        try:
            result = request.app.state.chat_service.ask(site, body.message.strip(), body.session_id)
            return ChatResponse(**result)
        except RuntimeError as exc:
            status = 503 if "GEMINI_API_KEY" in str(exc) else 502
            detail = "Chat service is not configured" if status == 503 else "The assistant could not answer right now"
            raise HTTPException(status_code=status, detail=detail) from exc

    @router.delete("/api/v1/public/chat", status_code=204)
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def clear_public_chat(request: Request, session_id: UUID):
        site = sites.get("sur-en-precios")
        if site is None:
            raise HTTPException(status_code=503, detail="Public chat site is not configured")
        origin = request.headers.get("origin")
        if not origin or (
            origin not in site.allowed_origins and origin != PUBLIC_WIDGET_ORIGIN
        ):
            raise HTTPException(status_code=403, detail="Origin is not allowed for public chat")
        request.app.state.chat_service.clear_session(site, session_id)
        return Response(status_code=204)

    return router, limiter
