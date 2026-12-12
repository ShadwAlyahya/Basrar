"""All deployment configuration comes from environment variables (or a .env file). Nothing secret lives in source code."""
import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger("basrar")


def _bool(name, default):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _int(name, default):
    try: return int(os.getenv(name, default))
    except ValueError: return int(default)


ENV = os.getenv("BASRAR_ENV", "development").strip().lower()
IS_PROD = ENV in ("production", "prod")

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    if IS_PROD:
        raise RuntimeError("JWT_SECRET must be set when BASRAR_ENV=production (use a random 48+ character value).")
    JWT_SECRET = secrets.token_urlsafe(48)
    log.warning("JWT_SECRET is not set: using an ephemeral development secret. All sign-ins are invalidated on every restart.")
if IS_PROD and len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET is too short: use at least 32 random characters, e.g.  python -c \"import secrets; print(secrets.token_urlsafe(64))\"")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = _int("ACCESS_TOKEN_MINUTES", 8 * 60)

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]

# Database: any SQLAlchemy URL. SQL Server stays the default engine (see database.py); the LocalDB string is only a development fallback.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Guest mode: a real, limited, server-enforced account (not a client-side flag).
GUEST_ENABLED = _bool("GUEST_ENABLED", True)
GUEST_TOKEN_HOURS = _int("GUEST_TOKEN_HOURS", 24)
GUEST_MAX_ANALYSES = _int("GUEST_MAX_ANALYSES", 3)
GUEST_MAX_UPLOAD_MB = _int("GUEST_MAX_UPLOAD_MB", 5)
USER_MAX_UPLOAD_MB = _int("USER_MAX_UPLOAD_MB", 50)

# Saved analyses (history). Registered users keep their analyses; guest data is purged after the TTL.
SESSION_STORE_DIR = os.getenv("SESSION_STORE_DIR", os.path.join(os.getcwd(), "data", "sessions"))
USER_RETENTION_DAYS = _int("USER_RETENTION_DAYS", 90)
GUEST_RETENTION_HOURS = _int("GUEST_RETENTION_HOURS", 24)

# Abuse protection (requests per window, per signed-in identity)
RATE_LIMITS = {"upload": (10, 3600), "run": (20, 3600), "chat": (60, 600), "auth": (10, 600)}
