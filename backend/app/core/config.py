"""
BRCRN Knowledge Center — Application Settings
All configuration is loaded from environment variables / .env file.
Never hardcode secrets anywhere in source code.
"""

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, EmailStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ─────────────────────────────────────────
    APP_NAME: str = "BRCRN Interactive Knowledge Center"
    APP_VERSION: str = "1.0.0"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    SECRET_KEY: str  # Required — no default

    # ── API ─────────────────────────────────────────────────
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000

    # ── CORS ─────────────────────────────────────────────────
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    # ── Storage (local disk) ─────────────────────────────────
    DOCUMENTS_DIR: str = "storage/documents"
    THUMBNAILS_DIR: str = "storage/thumbnails"

    # Absolute base URL the backend is publicly reachable at (e.g.
    # "http://localhost:8000"). Used to build absolute URLs for files served
    # from the /storage mount so a separate-origin frontend can load them.
    # Leave empty to return relative ("/storage/...") paths (same-origin/proxy).
    PUBLIC_BACKEND_URL: str = ""

    @property
    def public_backend_base(self) -> str:
        return self.PUBLIC_BACKEND_URL.rstrip("/")

    # ── Scraper / Importer ───────────────────────────────────
    SCRAPER_HTTP_TIMEOUT: int = 40
    # Nepal government sites frequently have expired/misconfigured TLS certs.
    # Default to not verifying certs when fetching source PDFs/pages.
    SCRAPER_VERIFY_SSL: bool = False
    # Scraped PDFs are NEVER stored on our server — only the external URL is
    # referenced. We optionally fetch each PDF transiently (in memory) to render
    # a first-page thumbnail; the PDF bytes are discarded, only the JPEG is kept.
    IMPORT_GENERATE_THUMBNAILS: bool = True
    IMPORT_THUMBNAIL_FETCH_TIMEOUT: int = 40

    # ── OCR (for scanned / image-only PDFs) ──────────────────
    # When native text extraction yields too little text, OCR the first pages
    # with Tesseract so scanned documents still classify. Local, no external API.
    OCR_ENABLED: bool = True
    OCR_MIN_TEXT_CHARS: int = 120   # below this, treat the PDF as scanned → OCR
    OCR_MAX_PAGES: int = 3          # OCR at most this many pages (speed cap)
    OCR_LANG: str = "eng+nep"       # Tesseract languages (English + Nepali)
    OCR_DPI: int = 200

    # ── Multi-site discovery ─────────────────────────────────
    # Sources crawled for PDFs. Every discovered PDF is recorded; only NEW ones
    # are classified, and only Chure-related ones are imported with a thumbnail.
    IMPORT_SOURCE_SITES: str = (
        "https://www.mofe.gov.np/,"
        "https://brcrn.gov.np/,"
        "http://frtc.gov.np/home"
    )

    @property
    def import_source_sites_list(self) -> list[str]:
        return [s.strip() for s in self.IMPORT_SOURCE_SITES.split(",") if s.strip()]

    DISCOVERY_INTERVAL_SECONDS: int = 30            # incremental check cadence
    DISCOVERY_MAX_PAGES_PER_SITE: int = 25          # bounded crawl on full runs
    DISCOVERY_FULL_USE_SELENIUM: bool = True        # render lazy pages (full crawl)
    DISCOVERY_INCREMENTAL_USE_SELENIUM: bool = False  # fast HTTP for 30s checks
    DISCOVERY_ON_STARTUP: bool = True               # kick a full crawl at boot

    # ── Selenium (headless browser for lazy-loaded pages) ────
    SELENIUM_ENABLED: bool = True
    SELENIUM_HEADLESS: bool = True
    SELENIUM_TIMEOUT: int = 45            # seconds for a single page load
    SELENIUM_SETTLE_SECONDS: float = 2.0  # wait after load for JS to settle
    SELENIUM_SCROLL_PAUSE: float = 1.0    # pause between lazy-load scrolls
    SELENIUM_MAX_SCROLLS: int = 12        # cap scrolls to avoid infinite pages
    SELENIUM_REMOTE_URL: str = ""         # optional remote webdriver (Selenium Grid)
    CHROME_BINARY_PATH: str = ""          # e.g. /usr/bin/chromium (set in Docker)
    CHROMEDRIVER_PATH: str = ""           # e.g. /usr/bin/chromedriver (set in Docker)

    # ── Database (direct asyncpg) ────────────────────────────
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_TIMEOUT: int = 30

    # ── Redis ────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── JWT ──────────────────────────────────────────────────
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # Refresh token is delivered as an httpOnly cookie so XSS cannot read it.
    # Secure is fine on localhost (a secure context); set False only if you must
    # serve the API over plain http on a non-localhost host during dev.
    COOKIE_SECURE: bool = True

    # ── Rate Limiting ────────────────────────────────────────
    RATE_LIMIT_PUBLIC: str = "100/minute"
    RATE_LIMIT_AUTHENTICATED: str = "300/minute"
    RATE_LIMIT_UPLOAD: str = "10/minute"

    # ── File Upload ──────────────────────────────────────────
    MAX_FILE_SIZE_MB: int = 50
    # Larger cap for event gallery media (videos).
    MAX_MEDIA_SIZE_MB: int = 300
    ALLOWED_MIME_TYPES: str = (
        "application/pdf,"
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document,"
        "image/jpeg,image/png,image/webp"
    )

    @property
    def allowed_mime_types_list(self) -> list[str]:
        return [m.strip() for m in self.ALLOWED_MIME_TYPES.split(",") if m.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    # ── ClamAV ───────────────────────────────────────────────
    CLAMAV_HOST: str = "localhost"
    CLAMAV_PORT: int = 3310
    CLAMAV_ENABLED: bool = True

    # ── Email ────────────────────────────────────────────────
    RESEND_API_KEY: str = ""
    EMAIL_FROM: EmailStr = "noreply@brcrn.gov.np"
    EMAIL_FROM_NAME: str = "BRCRN Knowledge Center"

    # ── AI ───────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    AI_ENABLED: bool = False

    # ── Local Model (Ollama — local, OpenAI-compatible, no external API) ──
    # Used to classify Chure relevance + document type. Free and fully local.
    # Falls back to the keyword heuristic whenever the model is unavailable.
    # Native Ollama (installed on the host, not Docker). On a co-located server
    # this is localhost; if the API ever runs in a container again, override to
    # http://host.docker.internal:11434/v1 in .env.
    LOCAL_MODEL_ENABLED: bool = True
    LOCAL_MODEL_BASE_URL: str = "http://localhost:11434/v1"
    LOCAL_MODEL: str = "llama3.1:8b"
    LOCAL_MODEL_TIMEOUT: int = 120
    # How long Ollama keeps the model in RAM after a request. The model is only
    # loaded on demand (extraction / RAG); this frees the ~5 GB soon after use
    # instead of holding it. Kept a couple of minutes so a batch crawl doesn't
    # reload between documents.
    LOCAL_MODEL_KEEP_ALIVE: str = "2m"

    # ── Sentry ───────────────────────────────────────────────
    SENTRY_DSN: str = ""

    # ── Celery ───────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── Security ─────────────────────────────────────────────
    BYPASS_MAX_PER_DAY: int = 3
    SUPERADMIN_BYPASS_MAX_PER_DAY: int = 4
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_MINUTES: int = 15
    # Minimum reviewer panel required before content can auto-publish on
    # consensus. Below this, a submission cannot enter review.
    REVIEW_MIN_PANEL: int = 3
    # Hard cap on any URL the import pipeline fetches server-side (SSRF/DoS).
    IMPORT_MAX_FETCH_MB: int = 60
    # Reverse-proxy IPs/CIDRs whose X-Forwarded-For / CF-Connecting-IP headers we
    # trust. EMPTY = trust none → always use the direct peer IP (prevents header
    # spoofing of the login-lockout / audit IP). Set to your proxy's address when
    # deploying behind nginx/Cloudflare, e.g. ["127.0.0.1","10.0.0.0/8"].
    TRUSTED_PROXIES: list[str] = []

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_strong(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        if v == "CHANGE_ME_USE_openssl_rand_hex_64_output":
            raise ValueError("SECRET_KEY must be changed from default")
        return v

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton — call this everywhere."""
    return Settings()


settings = get_settings()
