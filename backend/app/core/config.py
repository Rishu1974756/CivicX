from functools import lru_cache
import os
from pathlib import Path
from typing import Any, List
import secrets

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Typed application settings loaded lazily from environment and .env."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "CivicX API"
    APP_VERSION: str = "2.0.0"
    APP_ENV: str = "development"
    APP_MODE: str = "demo"  # Strictly server-controlled: "demo" | "production"
    FAST_DEMO_MODE: bool = True
    DEBUG: bool = False

    CORS_ORIGINS: str = "http://localhost:5174,http://127.0.0.1:5174"
    FRONTEND_URL: str = "http://localhost:5174"
    BACKEND_URL: str = "http://127.0.0.1:8000"

    # Auth / JWT & Rate limiting
    JWT_SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    RATE_LIMIT_ENABLED: bool = True
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 30
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Google OAuth (optional; enables "Continue with Google")
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""

    # AI providers
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    FAST_DEMO_GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    FAST_DEMO_GROQ_MODEL: str = "openai/gpt-oss-20b"
    GEMINI_TIMEOUT_SECONDS: float = 20.0
    GROQ_TIMEOUT_SECONDS: float = 15.0
    DUPLICATE_CHECK_TIMEOUT_SECONDS: float = 1.5

    # Database
    MONGODB_URI: str = ""
    MONGODB_DB_NAME: str = "one_click_report"

    # Cloudinary & Staging lifecycle
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    STAGING_TTL_SECONDS: int = 86400

    # Swachhata authority API
    SWACHHATA_API_BASE_URL: str = "http://api.swachh.city"
    SWACHHATA_VENDOR_NAME: str = ""
    SWACHHATA_ACCESS_KEY: str = ""
    SWACHHATA_API_KEY: str = ""

    # eGov DIGIT PGR Integration (optional; disabled until authorized)
    DIGIT_PGR_BASE_URL: str = ""
    DIGIT_PGR_TENANT_ID: str = ""
    DIGIT_PGR_AUTH_TOKEN: str = ""
    DIGIT_PGR_ENABLED: bool = False

    # Verified Official Email Fallback & Per-User Gmail API / Demo Routing
    EMAIL_PROVIDER: str = "gmail_api"  # "gmail_api" | "smtp" (smtp reserved for non-citizen-complaint utility/adapter fallback)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    EMAIL_DISPATCH_ENABLED: bool = False

    # Strict Demo Mode & Per-User Gmail API Submission / Thread Monitoring
    DEMO_RECIPIENT_EMAIL: str = ""
    DEMO_APPROVED_REPLY_SENDERS: str = ""
    GMAIL_CLIENT_ID: str = ""
    GMAIL_CLIENT_SECRET: str = ""
    GMAIL_REDIRECT_URI: str = "http://localhost:8000/api/auth/gmail/callback"
    GMAIL_TOKEN_ENCRYPTION_KEY: str = ""
    # Deprecated centralized fields retained only as non-required backwards-compat placeholders
    GMAIL_REFRESH_TOKEN: str = ""
    GMAIL_SERVICE_EMAIL: str = ""
    GMAIL_POLL_INTERVAL_SECONDS: int = 10
    GMAIL_MONITORING_ENABLED: bool = False
    GMAIL_MAX_THREADS_PER_CYCLE: int = 25

    # Geocoding & HTTP
    NOMINATIM_URL: str = "https://nominatim.openstreetmap.org/reverse"
    NOMINATIM_USER_AGENT: str = "CivicX/2.0"
    HTTP_TIMEOUT_SECONDS: float = 30.0
    MAX_IMAGE_BYTES: int = 10 * 1024 * 1024
    IMAGE_MAX_DIMENSION_FOR_AI: int = 1600
    FAST_DEMO_IMAGE_MAX_DIM: int = 960
    FAST_DEMO_JPEG_QUALITY: int = 80

    # RAG / Knowledge Base (supports local persistent Chroma or remote Chroma service)
    KNOWLEDGE_DIR: str = str(PROJECT_ROOT / "data" / "knowledge")
    CHROMA_PERSIST_DIR: str = str(PROJECT_ROOT / "backend" / "chroma_store")
    CHROMA_SERVER_HOST: str = ""
    CHROMA_SERVER_PORT: int = 8001
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_CACHE_DIR: str = str(PROJECT_ROOT / "backend" / ".model_cache")
    EMBEDDING_QUANTIZED: bool = False
    RAG_WARMUP_ON_STARTUP: bool = False

    # Optional Firebase Cloud Messaging for future mobile push notifications
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CREDENTIALS_JSON: str = ""

    @field_validator("*", mode="before")
    @classmethod
    def _normalize_env_whitespace(cls, value: Any, info: ValidationInfo) -> Any:
        """Trim leading/trailing whitespace (and accidental matching outer quotes on URIs/keys) from env inputs."""
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if (
            info.field_name in {
                "MONGODB_URI",
                "MONGODB_DB_NAME",
                "FRONTEND_URL",
                "BACKEND_URL",
                "GOOGLE_REDIRECT_URI",
                "GMAIL_REDIRECT_URI",
                "CORS_ORIGINS",
                "SWACHHATA_API_BASE_URL",
                "DIGIT_PGR_BASE_URL",
                "NOMINATIM_URL",
                "CHROMA_SERVER_HOST",
            }
            and len(cleaned) >= 2
            and cleaned[0] == cleaned[-1]
            and cleaned[0] in ('"', "'")
        ):
            cleaned = cleaned[1:-1].strip()
        return cleaned

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def has_cloudinary_config(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME.strip()
            and self.CLOUDINARY_API_KEY.strip()
            and self.CLOUDINARY_API_SECRET.strip()
        )

    @property
    def has_swachhata_config(self) -> bool:
        return bool(self.SWACHHATA_VENDOR_NAME.strip() and self.SWACHHATA_ACCESS_KEY.strip())

    @property
    def has_google_oauth_config(self) -> bool:
        return bool(
            self.GOOGLE_CLIENT_ID.strip()
            and self.GOOGLE_CLIENT_SECRET.strip()
            and self.GOOGLE_REDIRECT_URI.strip()
        )

    @property
    def has_digit_pgr_config(self) -> bool:
        return bool(
            self.DIGIT_PGR_BASE_URL.strip()
            and self.DIGIT_PGR_TENANT_ID.strip()
            and self.DIGIT_PGR_AUTH_TOKEN.strip()
        )

    @property
    def app_mode(self) -> str:
        return "production" if self.APP_MODE.strip().lower() == "production" else "demo"

    @property
    def is_demo_mode(self) -> bool:
        return self.app_mode != "production"

    @property
    def fast_demo_enabled(self) -> bool:
        return bool(self.FAST_DEMO_MODE)

    @property
    def effective_gemini_model(self) -> str:
        if self.fast_demo_enabled and self.FAST_DEMO_GEMINI_MODEL.strip():
            return self.FAST_DEMO_GEMINI_MODEL.strip()
        return self.GEMINI_MODEL.strip()

    @property
    def effective_groq_model(self) -> str:
        if self.fast_demo_enabled and self.FAST_DEMO_GROQ_MODEL.strip():
            return self.FAST_DEMO_GROQ_MODEL.strip()
        return self.GROQ_MODEL.strip()

    @property
    def effective_ai_image_dimension(self) -> int:
        if self.fast_demo_enabled:
            return min(int(self.FAST_DEMO_IMAGE_MAX_DIM), int(self.IMAGE_MAX_DIMENSION_FOR_AI))
        return int(self.IMAGE_MAX_DIMENSION_FOR_AI)

    @property
    def demo_authority_email(self) -> str:
        return self.DEMO_RECIPIENT_EMAIL.strip().lower()

    @property
    def demo_approved_reply_senders_list(self) -> List[str]:
        items = [
            sender.strip().lower()
            for sender in self.DEMO_APPROVED_REPLY_SENDERS.split(",")
            if sender.strip()
        ]
        if self.demo_authority_email and self.demo_authority_email not in items:
            items.append(self.demo_authority_email)
        return items

    @property
    def effective_gmail_redirect_uri(self) -> str:
        configured = self.GMAIL_REDIRECT_URI.strip()
        if configured:
            return configured
        base = self.BACKEND_URL.strip().rstrip("/") or "http://localhost:8000"
        return f"{base}/api/auth/gmail/callback"

    @property
    def effective_gmail_poll_interval_seconds(self) -> int:
        raw = int(self.GMAIL_POLL_INTERVAL_SECONDS or 10)
        if self.is_demo_mode:
            return max(5, raw)
        return max(30, raw)

    @property
    def has_gmail_oauth_config(self) -> bool:
        return bool(
            self.GMAIL_CLIENT_ID.strip()
            and self.GMAIL_CLIENT_SECRET.strip()
            and self.effective_gmail_redirect_uri
        )

    @property
    def has_gmail_config(self) -> bool:
        """True when per-user Gmail OAuth client credentials are configured."""
        return self.has_gmail_oauth_config

    @property
    def has_smtp_config(self) -> bool:
        return bool(
            self.SMTP_HOST.strip()
            and self.SMTP_FROM_EMAIL.strip()
        )

    @property
    def has_demo_email_config(self) -> bool:
        return bool(self.demo_authority_email and self.has_gmail_oauth_config)

    def validate_runtime_config(self) -> List[str]:
        """Return non-secret configuration warnings checked at startup."""
        warnings: List[str] = []

        # Detect raw OS env vars that had leading/trailing whitespace (already stripped by validator)
        trimmed_keys: List[str] = []
        for field_name in type(self).model_fields:
            raw_val = os.environ.get(field_name)
            if isinstance(raw_val, str) and raw_val != raw_val.strip():
                trimmed_keys.append(field_name)
        if trimmed_keys:
            warnings.append(
                f"Environment variable(s) had leading/trailing whitespace and were trimmed: {', '.join(sorted(trimmed_keys))}."
            )

        # Detect unexpected internal whitespace / newlines inside single-token URLs, URIs, and credentials
        no_internal_ws_fields = (
            "MONGODB_URI",
            "MONGODB_DB_NAME",
            "FRONTEND_URL",
            "BACKEND_URL",
            "GOOGLE_REDIRECT_URI",
            "GMAIL_REDIRECT_URI",
            "GEMINI_API_KEY",
            "GROQ_API_KEY",
            "JWT_SECRET_KEY",
            "CLOUDINARY_CLOUD_NAME",
            "CLOUDINARY_API_KEY",
            "CLOUDINARY_API_SECRET",
            "GOOGLE_CLIENT_ID",
            "GOOGLE_CLIENT_SECRET",
            "GMAIL_CLIENT_ID",
            "GMAIL_CLIENT_SECRET",
            "GMAIL_TOKEN_ENCRYPTION_KEY",
            "DEMO_RECIPIENT_EMAIL",
        )
        for field_name in no_internal_ws_fields:
            val = getattr(self, field_name, "")
            if isinstance(val, str) and val and any(ch.isspace() for ch in val):
                warnings.append(f"{field_name} contains internal whitespace or newline characters.")

        for origin in self.cors_origins_list:
            if any(ch.isspace() for ch in origin):
                warnings.append("CORS_ORIGINS contains an origin with internal whitespace.")
                break

        if self.GMAIL_MONITORING_ENABLED and not self.has_gmail_oauth_config:
            warnings.append("GMAIL_MONITORING_ENABLED=true requires GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET.")

        if self.is_demo_mode and self.EMAIL_DISPATCH_ENABLED:
            if not self.demo_authority_email:
                warnings.append("APP_MODE=demo with EMAIL_DISPATCH_ENABLED=true requires DEMO_RECIPIENT_EMAIL.")
            if not self.has_gmail_oauth_config:
                warnings.append("GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET not configured; per-user Gmail OAuth is unavailable.")
            if not self.GMAIL_TOKEN_ENCRYPTION_KEY.strip():
                if self.APP_ENV.lower() == "production":
                    warnings.append("GMAIL_TOKEN_ENCRYPTION_KEY is required in production to encrypt Gmail OAuth tokens.")
                else:
                    warnings.append("GMAIL_TOKEN_ENCRYPTION_KEY is unset; using deterministic dev key derivation.")
        return warnings

    def startup_diagnostics(self) -> dict:
        """Non-secret configuration status check suitable for startup logging and /health."""
        return {
            "app_env": self.APP_ENV,
            "app_mode": "demo" if self.is_demo_mode else "production",
            "fast_demo_mode": self.fast_demo_enabled,
            "mongodb_configured": bool(self.MONGODB_URI.strip()),
            "google_oauth_configured": self.has_google_oauth_config,
            "cloudinary_configured": self.has_cloudinary_config,
            "gemini_configured": bool(self.GEMINI_API_KEY.strip()),
            "groq_configured": bool(self.GROQ_API_KEY.strip()),
            "swachhata_configured": self.has_swachhata_config,
            "digit_pgr_configured": self.has_digit_pgr_config,
            "smtp_configured": self.has_smtp_config,
            "gmail_api_configured": self.has_gmail_oauth_config,
            "gmail_oauth_configured": self.has_gmail_oauth_config,
            "gmail_encryption_configured": bool(self.GMAIL_TOKEN_ENCRYPTION_KEY.strip()),
            "demo_email_configured": self.has_demo_email_config,
            "chroma_remote": bool(self.CHROMA_SERVER_HOST.strip()),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
