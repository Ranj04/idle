from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # Auth / sessions. secret_key MUST be overridden via env in production.
    secret_key: str = "dev-insecure-secret-change-me-in-production-0000"
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 60 * 60 * 24 * 30  # 30 days

    # One-time passcodes.
    otp_ttl_seconds: int = 600  # 10 minutes
    otp_max_verify_attempts: int = 5

    # request-otp rate limit (per email, fixed window).
    otp_rate_limit: int = 5
    otp_rate_window_seconds: int = 300  # 5 minutes

    # send-message rate limit (per user + activity, fixed window).
    message_rate_limit: int = 20
    message_rate_window_seconds: int = 60

    # report rate limit (per user, fixed window).
    report_rate_limit: int = 10
    report_rate_window_seconds: int = 3600

    # Push notifications. Dev: log to console. Prod: set true to send via Expo.
    push_enabled: bool = False


settings = Settings()
