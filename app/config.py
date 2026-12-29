from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    gemini_fallback_api_key: str = ""
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-flash"
    local_embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    tavily_api_key: str = ""
    panalera_api_base_url: str = "https://panalera-gianluca-backend.vercel.app"
    panalera_site_id: str = "panalera-gianluca"
    sites_config: Path = Path("sites.json")
    documents_dir: Path = Path("documents")
    vector_dir: Path = Path("var/chroma")
    allowed_origins: str = "http://localhost:5173"
    rate_limit_per_minute: int = 20
    max_message_chars: int = 4000
    conversation_ttl_seconds: int = 3600
    conversation_max_messages: int = 10
    conversation_max_sessions: int = 1000
    langgraph_studio_site_id: str = ""
    client_api_keys: dict[str, str] = Field(
        default_factory=dict,
        validation_alias="CHATBOT_CLIENT_KEYS_JSON",
        repr=False,
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
