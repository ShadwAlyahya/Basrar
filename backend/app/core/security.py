"""Password hashing and the database-backed current-user dependency (used by the /datasets routes).
Token signing/verification lives in principal.py; the signing secret comes from the environment (settings.py), never from source."""
from datetime import timedelta

import bcrypt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.principal import make_token, principal_from_token
from app.models.user import User

MAX_PASSWORD_BYTES = 72          # bcrypt's hard limit; longer passwords are rejected at registration instead of being silently truncated


def _pw(plain: str) -> bytes:
    return plain.encode("utf-8")[:MAX_PASSWORD_BYTES]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(_pw(plain_password), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(_pw(password), bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    minutes = int(expires_delta.total_seconds() // 60) if expires_delta else None
    return make_token(str(data["sub"]), "user", minutes=minutes, email=str(data["sub"]))


def get_current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    """A registered (non-guest) user, looked up in the database. Guests have no user row and are refused here."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    p = principal_from_token(authorization.split(" ", 1)[1].strip())
    if p.is_guest:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Create a free account to use this feature.")
    user = db.query(User).filter(func.lower(User.email) == (p.email or "").lower()).first()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    return user
