from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Application
    app_name: str = "Recallo"
    app_env: str = "development"
    app_debug: bool = True
    api_prefix: str = "/api"

    # Database
    database_url: str
    # OpenAI
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Transcript background worker
    transcript_worker_poll_seconds: float = 5.0
    transcript_worker_stale_after_seconds: int = 1800

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = (
        "http://127.0.0.1:8000/api/auth/google/callback"
    )

    # Encryption
    token_encryption_key: SecretStr = SecretStr("")

    #Session
    session_secret_key: SecretStr = SecretStr("")
    session_max_age_seconds: int = 604800  # 7 days

    # MCP internal authentication
    mcp_internal_shared_secret: SecretStr = SecretStr("")

    # Production deployment: mount MCP inside the FastAPI ASGI application.
    # Local development keeps the separate MCP process on port 8001.
    mcp_in_process: bool = False
    mcp_allowed_hosts: str = "127.0.0.1:*,localhost:*"
    mcp_allowed_origins: str = ""

    # Cloudflare Pages Functions -> Render origin protection.
    api_proxy_secret: SecretStr = SecretStr("")

    # Frontend
    frontend_origin: str = "http://127.0.0.1:5500"

    # MCP Server
    mcp_server_url: str = "http://127.0.0.1:8001/mcp"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()