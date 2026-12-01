import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.chat import create_chat_router
from app.config import get_settings
from app.services.chat_service import ChatService
from app.sites import load_sites

logging.basicConfig(level=logging.INFO)
settings = get_settings()
ROOT = Path(__file__).resolve().parent.parent
config_path = settings.sites_config if settings.sites_config.is_absolute() else ROOT / settings.sites_config
documents_root = settings.documents_dir if settings.documents_dir.is_absolute() else ROOT / settings.documents_dir
SITES = load_sites(config_path.resolve(), documents_root.resolve())
unknown_client_sites = set(settings.client_api_keys) - set(SITES)
if unknown_client_sites:
    raise ValueError("CHATBOT_CLIENT_KEYS_JSON references an unknown site")
client_keys = [key for key in settings.client_api_keys.values() if key]
if len(client_keys) != len(settings.client_api_keys):
    raise ValueError("CHATBOT_CLIENT_KEYS_JSON must not contain empty keys")
if len(client_keys) != len(set(client_keys)):
    raise ValueError("Each site must have a distinct API key")
app = FastAPI(title="Chatbot IA multisitio", version="0.1.0")
app.state.chat_service = ChatService(settings)
router, limiter = create_chat_router(settings, SITES)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
cors_origins = sorted(set(settings.cors_origins).union(*(site.allowed_origins for site in SITES.values())))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(router)

FRONTEND_DIR = ROOT / "frontend"


@app.get("/", include_in_schema=False)
async def frontend_index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/chenque-bot.css", include_in_schema=False)
async def frontend_stylesheet():
    return FileResponse(FRONTEND_DIR / "chenque-bot.css")


@app.get("/chenque-bot.js", include_in_schema=False)
async def frontend_script():
    return FileResponse(FRONTEND_DIR / "chenque-bot.js")


@app.get("/health")
async def health():
    return {"status": "ok"}
