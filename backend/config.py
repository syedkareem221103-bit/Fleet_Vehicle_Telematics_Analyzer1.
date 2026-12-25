import logging
import os
import secrets
from pathlib import Path
from typing import List

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PRE_ENV_KEYS = set(os.environ.keys())
load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger("fleet_os.security")

ENV: str = os.environ.get("ENV", "development").strip().lower()
IS_PRODUCTION: bool = ENV == "production"

JWT_ALGORITHM: str = "HS256"


def _load_jwt_secret() -> str:
    raw = (
        os.environ.get("JWT_SECRET")
        or os.environ.get("FLEET_OS_SECRET")
        or ""
    ).strip()

    if IS_PRODUCTION:
        if len(raw) < 32 or "replace-with" in raw.lower():
            raise RuntimeError(
                "Security error: JWT_SECRET (min 32 random chars) must be set when ENV=production."
            )
        return raw

    if not raw or "replace-with" in raw.lower():
        logger.warning(
            "JWT_SECRET is not configured in .env; using an ephemeral random key for this dev process."
        )
        return secrets.token_urlsafe(48)
    return raw


JWT_SECRET: str = _load_jwt_secret()


def _load_token_ttl_minutes() -> int:
    raw = os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30").strip()
    try:
        minutes = int(raw)
    except ValueError:
        minutes = 30
    return max(5, min(minutes, 30))


ACCESS_TOKEN_EXPIRE_MINUTES: int = _load_token_ttl_minutes()


def _load_demo_mode() -> bool:
    if IS_PRODUCTION and "DEMO_MODE" not in _PRE_ENV_KEYS:
        return False
    raw = os.environ.get("DEMO_MODE")
    if raw is None or raw.strip() == "":
        return not IS_PRODUCTION
    return raw.strip().lower() in ("1", "true", "yes", "on")


DEMO_MODE: bool = _load_demo_mode()


def _load_cors_origins() -> List[str]:
    default_origins = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )
    raw = os.environ.get("CORS_ORIGINS", default_origins)
    origins = [
        o.strip().rstrip("/")
        for o in raw.split(",")
        if o.strip() and o.strip() != "*"
    ]
    if not origins and not IS_PRODUCTION:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return origins


CORS_ORIGINS: List[str] = _load_cors_origins()


def _load_max_upload_bytes() -> int:
    raw = os.environ.get("MAX_UPLOAD_MB", "20").strip()
    try:
        mb = int(raw)
    except ValueError:
        mb = 20
    mb = max(1, min(mb, 50))
    return mb * 1024 * 1024


MAX_CSV_UPLOAD_BYTES: int = _load_max_upload_bytes()


# Generative AI Copilot configuration (kept strictly server-side)
LLM_PROVIDER: str = os.environ.get("LLM_PROVIDER", "auto").strip().lower()
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
OLLAMA_BASE_URL: str = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/")
OLLAMA_MODEL: str = os.environ.get("OLLAMA_MODEL", "llama3.2").strip()

