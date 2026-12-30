from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.config.database_url import normalize_database_urls


class Settings(BaseSettings):
    """Central application configuration, sourced from environment variables (.env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    app_env: str = Field(default="local", alias="APP_ENV")
    app_name: str = Field(default="finance-automation-platform", alias="APP_NAME")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    cors_allowed_origins: str = Field(default="http://localhost:3000", alias="CORS_ALLOWED_ORIGINS")

    # --- Database ---
    database_url: str = Field(
        default="postgresql+asyncpg://fap_user:fap_dev_password@localhost:5432/fap_db",
        alias="DATABASE_URL",
    )
    database_url_sync: str = Field(
        default="postgresql+psycopg2://fap_user:fap_dev_password@localhost:5432/fap_db",
        alias="DATABASE_URL_SYNC",
    )

    # --- Redis ---
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    celery_result_backend: str = Field(default="redis://localhost:6379/1", alias="CELERY_RESULT_BACKEND")

    # --- RabbitMQ / Celery ---
    celery_broker_url: str = Field(
        default="amqp://fap_user:fap_dev_password@localhost:5672//", alias="CELERY_BROKER_URL"
    )

    # --- Azure Blob Storage ---
    azure_storage_connection_string: str = Field(default="", alias="AZURE_STORAGE_CONNECTION_STRING")
    azure_storage_container_name: str = Field(default="documents", alias="AZURE_STORAGE_CONTAINER_NAME")

    # --- Entra ID ---
    entra_tenant_id: str = Field(default="", alias="ENTRA_TENANT_ID")
    entra_api_client_id: str = Field(default="", alias="ENTRA_API_CLIENT_ID")
    entra_api_application_id_uri: str = Field(default="", alias="ENTRA_API_APPLICATION_ID_URI")
    entra_jwks_uri: str = Field(default="", alias="ENTRA_JWKS_URI")
    entra_issuer: str = Field(default="", alias="ENTRA_ISSUER")
    auth_dev_mode: bool = Field(default=True, alias="AUTH_DEV_MODE")
    auth_dev_mode_shared_secret: str = Field(
        default="dev-only-insecure-secret", alias="AUTH_DEV_MODE_SHARED_SECRET"
    )

    # --- Approval thresholds (integer cents, USD) ---
    approval_threshold_l1_max: int = Field(default=100_000, alias="APPROVAL_THRESHOLD_L1_MAX")
    approval_threshold_l2_max: int = Field(default=1_000_000, alias="APPROVAL_THRESHOLD_L2_MAX")

    # --- Rate limiting ---
    rate_limit_default: str = Field(default="100/minute", alias="RATE_LIMIT_DEFAULT")
    rate_limit_write: str = Field(default="30/minute", alias="RATE_LIMIT_WRITE")

    # --- OpenTelemetry ---
    otel_service_name: str = Field(default="fap-backend", alias="OTEL_SERVICE_NAME")
    otel_exporter: str = Field(default="console", alias="OTEL_EXPORTER")

    # --- Outbox relay ---
    outbox_relay_poll_seconds: float = Field(default=3.0, alias="OUTBOX_RELAY_POLL_SECONDS")
    outbox_relay_batch_size: int = Field(default=50, alias="OUTBOX_RELAY_BATCH_SIZE")

    # --- Self-serve (local) auth: SMB Finance Manager product ---
    jwt_secret_key: str = Field(default="dev-only-insecure-jwt-secret", alias="JWT_SECRET_KEY")
    jwt_access_token_ttl_days: int = Field(default=7, alias="JWT_ACCESS_TOKEN_TTL_DAYS")
    email_verification_ttl_hours: int = Field(default=24, alias="EMAIL_VERIFICATION_TTL_HOURS")
    # When true, self-serve signups are created already email-verified and can
    # log in immediately — an escape hatch for deployments that can't actually
    # deliver the verification email (no verified sending domain, or no
    # Celery/Redis to run the send task). Leave false wherever real email works.
    auth_auto_verify_email: bool = Field(default=False, alias="AUTH_AUTO_VERIFY_EMAIL")
    password_reset_ttl_hours: int = Field(default=2, alias="PASSWORD_RESET_TTL_HOURS")
    # Send account emails (password reset) straight from the API instead of through the outbox and a
    # Celery worker. The hosted beta runs no worker, so without this they would never be sent. Turn
    # it off only if you run the worker and its outbox relay, or each email would go out twice.
    send_auth_emails_inline: bool = Field(default=True, alias="SEND_AUTH_EMAILS_INLINE")
    frontend_base_url: str = Field(default="http://localhost:3000", alias="FRONTEND_BASE_URL")
    # Where replies to emails we send (beta invitations) should go.
    support_email: str = Field(default="support@finverlo.com", alias="SUPPORT_EMAIL")

    # --- Database TLS ---
    # Blank (default) leaves the drivers' own behaviour: opportunistic TLS
    # ("prefer"), which is fine locally and in CI. Hosted Postgres that
    # refuses non-TLS connections (Render's external URL answers "SSL/TLS
    # required") needs this set to "require" — the app and the migration
    # step then insist on TLS instead of relying on negotiation. One flag
    # for both drivers so it can't drift between DATABASE_URL and
    # DATABASE_URL_SYNC.
    database_ssl: Literal["", "disable", "allow", "prefer", "require", "verify-ca", "verify-full"] = Field(
        default="", alias="DATABASE_SSL"
    )

    # --- Health check ---
    # Postgres always decides healthy vs unhealthy. Redis only does when
    # this is true. Off by default because the SMB deployment doesn't run
    # Redis (no Celery worker, local auth, in-memory rate limiting), so a
    # missing Redis made /health return 503 forever — which looks like an
    # outage to any uptime monitor or load balancer. Set REDIS_REQUIRED=true
    # when running with workers/Entra, where Redis really is a hard dependency.
    redis_required: bool = Field(default=False, alias="REDIS_REQUIRED")

    # The original AP-automation endpoints (/vendors, /invoices, /payments,
    # /purchase-orders, /approvals, /audit-log, /me, /users) authenticate with
    # Entra ID, are not scoped to a business, and answer 500 to the platform's
    # own logins. They are not part of the SMB product and are not mounted
    # unless this is explicitly enabled (e.g. in an Entra-based deployment).
    enable_legacy_ap_api: bool = Field(default=False, alias="ENABLE_LEGACY_AP_API")

    # Set in an isolated restore/drill environment that runs the app against
    # restored data: forces the email and WhatsApp senders to their console
    # (log-only) implementations and blanks the Stripe keys, so nothing can
    # reach a real customer or payment account. See docs/RECOVERY_RUNBOOK.md.
    disable_external_side_effects: bool = Field(default=False, alias="DISABLE_EXTERNAL_SIDE_EFFECTS")

    # Private beta: when true, only an email that the owner has moved to
    # "Invited" (or "Onboarded") on the beta waitlist can create an account.
    # Off by default so ordinary deployments keep open sign-up.
    registration_requires_invite: bool = Field(default=False, alias="REGISTRATION_REQUIRES_INVITE")

    # --- Landing-page "request a demo" form ---
    # Where to email a notification for each submission. Blank = no email,
    # requests are still saved and listed in the admin panel. With Resend's
    # sandbox key this must be the Resend account owner's own address.
    contact_inbox_email: str = Field(default="", alias="CONTACT_INBOX_EMAIL")

    # --- Outbound email (verification / password reset links) ---
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from_address: str = Field(default="noreply@example.com", alias="SMTP_FROM_ADDRESS")

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host)

    # --- Resend API (HTTPS-based email — see shared/infrastructure/email_sender.py
    # for why this exists alongside SMTP: outbound SMTP ports are silently
    # blocked on several free-tier hosts, including this app's own Render
    # deployment; preferred over SMTP whenever set). ---
    resend_api_key: str = Field(default="", alias="RESEND_API_KEY")

    @property
    def email_configured(self) -> bool:
        return bool(self.resend_api_key) or self.smtp_configured

    # --- Outbound WhatsApp (report delivery) ---
    # Explicit provider flag rather than an inferred "is a SID set" toggle
    # like smtp_configured — a Twilio SID being present is a less natural
    # on/off signal than an SMTP host being present.
    # Shared secret for the scheduled job that sends the WhatsApp summaries (POST /internal/summaries/send).
    # Empty disables the endpoint entirely.
    cron_secret: str = Field(default="", alias="CRON_SECRET")
    # Shared with the Gmail connector that sends outreach. Blank = the connector endpoints are off.
    outreach_key: str = Field(default="", alias="OUTREACH_KEY")
    whatsapp_provider: Literal["console", "twilio"] = Field(default="console", alias="WHATSAPP_PROVIDER")
    twilio_account_sid: str = Field(default="", alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str = Field(default="", alias="TWILIO_AUTH_TOKEN")
    twilio_whatsapp_from: str = Field(default="", alias="TWILIO_WHATSAPP_FROM")

    # --- AI Business Assistant ---
    # "groq" is the free-tier option (no card, console.groq.com); "anthropic"
    # is the paid one. Both go through IAiClient — see get_ai_client().
    ai_provider: Literal["console", "groq", "anthropic"] = Field(default="console", alias="AI_PROVIDER")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    # Verify the exact current model id in Anthropic's docs when wiring a
    # real key — this default is just a reasonable starting point.
    anthropic_model: str = Field(default="claude-sonnet-5", alias="ANTHROPIC_MODEL")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    # Groq rotates hosted models fairly often — if a call 404s with
    # "model_not_found", pull the current list from GET /openai/v1/models
    # and update these. `groq_model` handles the Assistant / Insights /
    # Forecasting (needs `tools` support); `groq_vision_model` is used only
    # when a request carries an image (the Receipt Scanner) and must have
    # "image" in its input_modalities.
    groq_model: str = Field(default="openai/gpt-oss-120b", alias="GROQ_MODEL")
    groq_vision_model: str = Field(default="qwen/qwen3.8-27b", alias="GROQ_VISION_MODEL")

    # AI Growth Center (internal). Each AI provider is optional; without a key the agents use fixed
    # rules and templates. Web search is needed only for discovering new leads and market topics.
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    local_ai_base_url: str = Field(default="", alias="LOCAL_AI_BASE_URL")
    local_ai_api_key: str = Field(default="", alias="LOCAL_AI_API_KEY")
    tavily_api_key: str = Field(default="", alias="TAVILY_API_KEY")
    growth_scheduler: bool = Field(default=True, alias="GROWTH_SCHEDULER")

    # --- One-time demo-account seeding (free-tier hosts with no shell access) ---
    # Blank by default, which disables the endpoint entirely (see api/seed.py).
    seed_secret: str = Field(default="", alias="SEED_SECRET")
    # Optional fixed passwords for the seeded accounts (see
    # shared/application/seed_demo_data.py). Blank = a random password per
    # account, returned once by the seed call. Never commit real values.
    seed_admin_password: str = Field(default="", alias="SEED_ADMIN_PASSWORD")
    seed_user_password: str = Field(default="", alias="SEED_USER_PASSWORD")

    # --- Stripe billing ---
    stripe_secret_key: str = Field(default="", alias="STRIPE_SECRET_KEY")
    stripe_webhook_secret: str = Field(default="", alias="STRIPE_WEBHOOK_SECRET")
    stripe_price_id_starter: str = Field(default="", alias="STRIPE_PRICE_ID_STARTER")
    stripe_price_id_pro: str = Field(default="", alias="STRIPE_PRICE_ID_PRO")
    # Personal accounts have one paid plan (Plus); accounting firms have two (Growth, Practice).
    stripe_price_id_personal: str = Field(default="", alias="STRIPE_PRICE_ID_PERSONAL")
    stripe_price_id_firm_growth: str = Field(default="", alias="STRIPE_PRICE_ID_FIRM_GROWTH")
    stripe_price_id_firm_practice: str = Field(default="", alias="STRIPE_PRICE_ID_FIRM_PRACTICE")

    @property
    def stripe_configured(self) -> bool:
        return bool(self.stripe_secret_key)

    # --- Error tracking (Sentry) ---
    # Blank by default — no error tracking at all until a real DSN is set,
    # same swap-by-config idea as every other optional integration here.
    sentry_dsn: str = Field(default="", alias="SENTRY_DSN")

    @model_validator(mode="after")
    def _normalize_database_urls(self) -> "Settings":
        """Accept a provider's connection string verbatim in DATABASE_URL
        (see app/config/database_url.py). DATABASE_URL_SYNC is then optional:
        derived from DATABASE_URL unless set explicitly.
        """
        try:
            async_url, sync_url = normalize_database_urls(self.database_url)
            self.database_url = async_url
            if "database_url_sync" in self.model_fields_set:
                _, sync_url = normalize_database_urls(self.database_url_sync)
            self.database_url_sync = sync_url
        except ArgumentError:
            # Unparseable: leave it alone so the failure surfaces where the
            # URL is actually used, with SQLAlchemy's own message.
            pass
        return self

    @model_validator(mode="after")
    def _dev_auth_only_in_local(self) -> "Settings":
        if self.auth_dev_mode and self.app_env != "local":
            raise ValueError("AUTH_DEV_MODE must not be enabled outside APP_ENV=local")
        return self

    @property
    def effective_database_ssl(self) -> str:
        """The TLS mode actually used for database connections. An explicit
        DATABASE_SSL always wins (including "disable"). Otherwise, Render's
        *external* hostnames (`*.render.com`) get "require": that endpoint
        answers "SSL/TLS required" to a plaintext attempt, and asyncpg's
        default "prefer" mode silently retries without TLS whenever the TLS
        attempt is closed, so any hiccup there surfaces as that misleading
        message. Anything else keeps the driver default: local Postgres, a
        docker-compose service, CI, and Render's short *internal* names
        (`dpg-...` with no domain), which are reached over Render's private
        network rather than the TLS-terminating external proxy.
        """
        if self.database_ssl:
            return self.database_ssl
        try:
            host = make_url(self.database_url).host or ""
        except ArgumentError:
            return ""
        # Hosted providers that only accept TLS connections.
        if host.endswith((".render.com", ".neon.tech")):
            return "require"
        return ""

    @property
    def is_local(self) -> bool:
        return self.app_env == "local"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Settings are cached for process lifetime; overridden in tests via dependency override."""
    return Settings()
