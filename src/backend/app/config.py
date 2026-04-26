"""Typed application settings.

Loaded once (cached) via ``get_settings()``. All environment variables are
read from the process environment and ``.env`` files.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    cors_origins: str = "http://localhost:3000"
    mcp_http_url: str = "http://127.0.0.1:8001"

    database_url: str = "sqlite+aiosqlite:///./kairos.db"
    database_echo: bool = False

    seed_on_startup: bool = True

    # --- Auth ---
    # When ``false`` (default), the backend runs single-user and every
    # request is attributed to an auto-created "local" user — preserves
    # the zero-config dev experience.
    # When ``true``, every non-public endpoint requires a session cookie.
    auth_enabled: bool = False
    auth_cookie_name: str = "kairos_session"
    # ``Secure`` + ``SameSite=None`` are only safe over HTTPS. Default
    # to the developer-friendly ``lax`` + non-secure; production env
    # must flip these.
    auth_cookie_secure: bool = False
    auth_cookie_samesite: str = "lax"
    auth_cookie_domain: str | None = None
    auth_session_ttl_days: int = 30

    # Bootstrap admin — when ``auth_enabled`` is true, an admin account is
    # provisioned on first boot using these credentials so the install
    # always has at least one account that can log in. Leave unset to
    # skip bootstrap (e.g. after the first run, when you've changed the
    # password through normal channels).
    kairos_admin_email: str | None = None
    kairos_admin_password: str | None = None
    kairos_admin_name: str = "Admin"

    # Registration gate — when ``false``, ``POST /api/v1/auth/register``
    # returns 403 so a self-hosted instance can ship without public
    # sign-up. Default ``true`` keeps the existing developer flow.
    allow_registration: bool = True

    # --- Object storage (Drive) ---
    # ``local`` writes bytes under ``storage_local_root``; ``s3`` streams
    # to an S3-compatible bucket using the ``s3_*`` settings below.
    storage_backend: str = "local"
    storage_local_root: str = "./storage"
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None  # e.g. MinIO / R2 / Wasabi
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_prefix: str = "drive/"

    # --- Mail / Calendar providers ---
    # SMTP outbound. All four values must be set for sending to be on.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_starttls: bool = True
    smtp_from_address: str | None = None

    # IMAP inbound sync. ``imap_enabled`` is the master switch so we
    # don't poll a misconfigured server on boot.
    imap_enabled: bool = False
    imap_host: str | None = None
    imap_port: int = 993
    imap_username: str | None = None
    imap_password: str | None = None
    imap_mailbox: str = "INBOX"
    imap_use_ssl: bool = True

    # CalDAV. ``caldav_base_url`` ends with the collection URL
    # (``/user/calendars/personal/``).
    caldav_enabled: bool = False
    caldav_base_url: str | None = None
    caldav_username: str | None = None
    caldav_password: str | None = None

    # --- API limits ---
    # 25 MiB is generous for JSON bodies (docs/sheets) and still small
    # enough to prevent a single POST from starving the event loop.
    # Large Drive uploads have their own streaming endpoint and are not
    # bounded by this header-based cap.
    max_request_bytes: int = 25 * 1024 * 1024
    # Fixed-window per-IP limiter. Set ``rate_limit_per_minute`` to 0
    # to disable. Burstier workloads (file uploads, bulk imports) live
    # under the backup endpoint which is already exempt from this cap
    # because it sits behind ``require_user``.
    rate_limit_per_minute: int = 600

    # --- Observability ---
    metrics_enabled: bool = True
    # When set, clients must send this token in ``Authorization: Bearer``
    # to read ``/metrics``. Leave unset for dev.
    metrics_token: str | None = None

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
