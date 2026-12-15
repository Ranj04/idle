from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Public, hard-coded fallback. Only acceptable for local dev.
DEV_SECRET_KEY = "dev-insecure-secret-change-me-in-production-0000"
DEV_ENVIRONMENTS = frozenset({"dev", "local"})
MIN_SECRET_KEY_BYTES = 32


class Settings(BaseSettings):
    """Application settings, loaded from environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "idle"
    environment: str = "dev"

    # Infra connection strings (used from Phase 1 onward).
    database_url: str = "postgresql+asyncpg://idle:idle@localhost:5432/idle"
    redis_url: str = "redis://localhost:6379/0"

    @property
    def database_url_sync(self) -> str:
        """Synchronous URL for Alembic migrations (psycopg2 driver)."""
        return self.database_url.replace("+asyncpg", "+psycopg2")

    # Object storage (MinIO in dev). Photos are private; access only via signed URLs.
    s3_endpoint_url: str = "http://localhost:9000"
    # Endpoint used when SIGNING URLs handed to clients. When the API talks to
    # MinIO over an internal hostname (e.g. http://minio:9000 in Docker) but
    # clients reach it elsewhere (e.g. http://localhost:9000), set this so signed
    # URLs are reachable from the device. Defaults to s3_endpoint_url.
    s3_public_endpoint_url: str | None = None
    s3_access_key: str = "idle"
    s3_secret_key: str = "idle12345"
    s3_bucket: str = "idle-photos"
    photo_url_ttl_seconds: int = 300  # short-lived signed URLs
    max_photo_bytes: int = 10_000_000  # 10 MB upload cap

    @property
    def s3_signing_endpoint(self) -> str:
        return self.s3_public_endpoint_url or self.s3_endpoint_url

    # Auth / sessions. secret_key MUST be overridden via env outside dev: the app
    # refuses to start with the default (or a short) key when ENVIRONMENT isn't dev.
    secret_key: str = DEV_SECRET_KEY
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 60 * 60 * 24 * 30  # 30 days

    # One-time passcodes.
    otp_ttl_seconds: int = 600  # 10 minutes
    otp_max_verify_attempts: int = 5

    # request-otp rate limit (per email, fixed window), plus a daily cap.
    otp_rate_limit: int = 5
    otp_rate_window_seconds: int = 300  # 5 minutes
    otp_daily_limit: int = 20

    # Outbound email (OTP delivery). "console" logs the email and is dev-only;
    # outside dev, select a registered provider (see app/mailer.py).
    email_backend: str = "console"

    # Content moderation. "allow_all" passes everything and is dev-only; outside
    # dev, select a registered provider (see app/moderation.py).
    moderation_backend: str = "allow_all"

    # send-message rate limit (per user + activity, fixed window).
    message_rate_limit: int = 20
    message_rate_window_seconds: int = 60

    # report rate limit (per user, fixed window).
    report_rate_limit: int = 10
    report_rate_window_seconds: int = 3600

    # Push notifications. Dev: log to console. Prod: set true to send via Expo.
    push_enabled: bool = False

    @property
    def is_dev(self) -> bool:
        return self.environment.strip().lower() in DEV_ENVIRONMENTS

    @model_validator(mode="after")
    def _fail_closed_outside_dev(self) -> "Settings":
        """Refuse to start outside dev with a forgeable JWT signing key."""
        if self.is_dev:
            return self
        if self.secret_key == DEV_SECRET_KEY:
            raise ValueError(
                f"SECRET_KEY is the public dev default; set a random SECRET_KEY "
                f"(ENVIRONMENT={self.environment!r})"
            )
        if len(self.secret_key.encode()) < MIN_SECRET_KEY_BYTES:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_BYTES} bytes outside dev "
                f"(ENVIRONMENT={self.environment!r})"
            )
        return self


settings = Settings()
