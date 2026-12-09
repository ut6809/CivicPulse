"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"

INSECURE_JWT_SECRETS = {
    "",
    "dev-only-change-in-production-civicpulse-secret-key-32bytes",
    "replace-with-a-long-random-secret-key-at-least-32-chars",
}

INSECURE_ADMIN_PASSWORDS = {
    "",
    "CivicPulseDemo!2026",
    "ChangeMeCivicPulse2026!",
    "admin123",
    "password",
}


class Settings(BaseSettings):
    """CivicPulse runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="CivicPulse", alias="APP_NAME")
    environment: str = Field(default="development", alias="ENVIRONMENT")
    database_url: str = Field(
        default=f"sqlite:///{DATA_DIR / 'civicpulse.db'}",
        alias="DATABASE_URL",
    )

    # Isolated Demo Environment (never touches production DB)
    demo_database_url: str = Field(
        default=f"sqlite:///{DATA_DIR / 'civicpulse_demo.db'}",
        alias="DEMO_DATABASE_URL",
    )
    seed_demo_data: bool = Field(default=False, alias="SEED_DEMO_DATA")
    enable_demo_sandbox: bool = Field(default=True, alias="ENABLE_DEMO_SANDBOX")
    demo_evaluator_username: str = Field(
        default="demo-evaluator@civicpulse.local",
        alias="DEMO_EVALUATOR_USERNAME",
    )
    demo_evaluator_password: str = Field(
        default="EvaluatorDemo!2026",
        alias="DEMO_EVALUATOR_PASSWORD",
    )

    # Admin auth credentials (supplied via env or securely provisioned in dev)
    admin_username: str = Field(default="admin@civicpulse.local", alias="ADMIN_USERNAME")
    admin_password: str = Field(default="CivicPulseDemo!2026", alias="ADMIN_PASSWORD")
    jwt_secret_key: str = Field(
        default="dev-only-change-in-production-civicpulse-secret-key-32bytes",
        alias="JWT_SECRET_KEY",
    )
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=480, alias="JWT_EXPIRE_MINUTES")

    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,https://civicpulse-frontend-one.vercel.app",
        alias="CORS_ORIGINS",
    )
    trusted_proxies_raw: str = Field(default="", alias="TRUSTED_PROXIES")

    # Rate limits (requests per window)
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    rate_limit_login_max: int = Field(default=10, alias="RATE_LIMIT_LOGIN_MAX")
    rate_limit_report_max: int = Field(default=15, alias="RATE_LIMIT_REPORT_MAX")
    rate_limit_track_max: int = Field(default=45, alias="RATE_LIMIT_TRACK_MAX")

    # AI / ML parameters
    geo_radius_meters: float = Field(default=150.0, alias="GEO_RADIUS_METERS")
    temporal_window_hours: float = Field(default=72.0, alias="TEMPORAL_WINDOW_HOURS")
    similarity_duplicate_threshold: float = Field(
        default=0.82, alias="SIMILARITY_DUPLICATE_THRESHOLD"
    )
    similarity_related_threshold: float = Field(
        default=0.58, alias="SIMILARITY_RELATED_THRESHOLD"
    )
    classifier_low_confidence_threshold: float = Field(
        default=0.45, alias="CLASSIFIER_LOW_CONFIDENCE_THRESHOLD"
    )
    embedding_model_name: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        alias="EMBEDDING_MODEL_NAME",
    )
    allow_offline_embedding_fallback: bool = Field(
        default=True, alias="ALLOW_OFFLINE_EMBEDDING_FALLBACK"
    )
    use_lightweight_embeddings: bool = Field(
        default_factory=lambda: os.environ.get("RENDER", "").lower() == "true",
        alias="USE_LIGHTWEIGHT_EMBEDDINGS",
    )

    # Candidate correlation weights (S = 0.45 * Semantic + 0.30 * Geo + 0.25 * Temporal)
    weight_semantic: float = 0.45
    weight_geographic: float = 0.30
    weight_temporal: float = 0.25

    # Optional Gemini Insights
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")
    gemini_cache_ttl_seconds: int = Field(default=300, alias="GEMINI_CACHE_TTL_SECONDS")

    # Upload limits
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB

    @field_validator(
        "admin_username",
        "admin_password",
        "jwt_secret_key",
        "gemini_api_key",
        "demo_evaluator_username",
        "demo_evaluator_password",
        mode="before",
    )
    @classmethod
    def _strip_whitespace(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins_raw.split(",") if o.strip()]

    @property
    def trusted_proxies(self) -> List[str]:
        return [p.strip() for p in self.trusted_proxies_raw.split(",") if p.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    def validate_production_security(self) -> None:
        """Fail fast in production when unsafe defaults or demo seeding are configured."""
        if not self.is_production:
            return
        if (
            self.jwt_secret_key in INSECURE_JWT_SECRETS
            or len(self.jwt_secret_key) < 32
        ):
            raise RuntimeError(
                "Production startup aborted: JWT_SECRET_KEY must be a non-default secret of at least 32 characters."
            )
        if (
            self.admin_password in INSECURE_ADMIN_PASSWORDS
            or len(self.admin_password) < 12
        ):
            raise RuntimeError(
                "Production startup aborted: ADMIN_PASSWORD must not use default/weak credentials and must be at least 12 characters."
            )
        if self.seed_demo_data:
            raise RuntimeError(
                "Production startup aborted: SEED_DEMO_DATA must be false in production."
            )


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
