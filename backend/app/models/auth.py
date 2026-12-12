"""Security bookkeeping tables. They are NEW tables, so deploying them never alters the existing `users` / `datasets` tables."""
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String

from app.core.database import Base


class OneTimeCode(Base):
    """E-mail verification and password-reset codes. Only an HMAC of the code is stored, with expiry and an attempt counter."""
    __tablename__ = "one_time_codes"
    id = Column(Integer, primary_key=True)
    email = Column(String(320), index=True, nullable=False)
    purpose = Column(String(16), nullable=False)          # "verify" | "reset"
    code_hash = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)


class LoginAttempt(Base):
    """Failed-login counter per e-mail, used for temporary account lock-out (brute-force protection)."""
    __tablename__ = "login_attempts"
    email = Column(String(320), primary_key=True)
    failures = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
