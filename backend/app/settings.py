"""Environment configuration. Every secret comes from the environment, never from code."""
import os
import secrets


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name) or default


APP_ENV = _env("APP_ENV", "development")
IS_DEV = APP_ENV == "development"

DATABASE_URL = _env("DATABASE_URL", "sqlite:///./dev.db")
if DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://"):
    # Supabase hands out plain postgres URLs; SQLAlchemy needs the driver name.
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.split("://", 1)[1]

# Supabase Auth (T09: decided 2026-12-23). Access tokens are verified with the project's public
# signing keys (JWKS), so the backend holds no auth secret. The publishable key is public by design:
# the frontend reads it from /api/v1/auth/config so it never has to live in a committed file.
SUPABASE_URL = _env("SUPABASE_URL").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = _env("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_JWT_ISSUER = f"{SUPABASE_URL}/auth/v1" if SUPABASE_URL else ""
SUPABASE_JWKS_URL = f"{SUPABASE_JWT_ISSUER}/.well-known/jwks.json" if SUPABASE_URL else ""
SUPABASE_JWT_AUDIENCE = "authenticated"

CORS_ORIGINS = [o.strip() for o in _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
PUBLIC_API_URL = _env("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
FRONTEND_URL = _env("FRONTEND_URL", "http://localhost:5173").rstrip("/")

# View-only share links to a design (TASKS.md #10): lifetime decided by the user on 2026-12-23.
SHARE_LINK_DAYS = int(_env("SHARE_LINK_DAYS", "14"))

# The Supabase user with this (confirmed) email gets the admin role on first sign-in.
ADMIN_EMAIL = _env("ADMIN_EMAIL").strip().lower()

AI_MODEL = _env("AI_MODEL", "claude-opus-5-5")
AI_EFFORT = _env("AI_EFFORT", "medium")
AI_ENABLED = _env("AI_ENABLED", "true") == "true"
AI_MAX_TOOL_ROUNDS = int(_env("AI_MAX_TOOL_ROUNDS", "6"))
# Requests per minute per client IP on the agent endpoint. Real quota is TBD (T16).
AI_RATE_PER_MINUTE = int(_env("AI_RATE_PER_MINUTE", "12"))

# Payment provider is TBD (T06): only the built-in sandbox exists. Live payments are blocked.
PAYMENT_MODE = _env("PAYMENT_MODE", "sandbox")
PAYMENT_WEBHOOK_SECRET = _env("PAYMENT_WEBHOOK_SECRET")
if not PAYMENT_WEBHOOK_SECRET:
    if not IS_DEV:
        raise RuntimeError("PAYMENT_WEBHOOK_SECRET must be set outside development")
    PAYMENT_WEBHOOK_SECRET = secrets.token_hex(32)
if PAYMENT_MODE != "sandbox":
    raise RuntimeError("Only PAYMENT_MODE=sandbox is implemented; live provider is TBD (T06)")
