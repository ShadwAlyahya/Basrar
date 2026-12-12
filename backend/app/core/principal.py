"""Who is calling: a registered user or a limited guest, proven by a signed token. Used by every protected route."""
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Header, HTTPException

from . import settings


@dataclass(frozen=True)
class Principal:
    id: str                    # stable owner key: user id/email, or "guest:<uuid>"
    kind: str                  # "user" | "guest"
    email: str | None = None

    @property
    def is_guest(self): return self.kind == "guest"


def make_token(sub: str, kind: str, minutes: int | None = None, email: str | None = None) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes if minutes is not None else settings.ACCESS_TOKEN_MINUTES)
    payload = {"sub": sub, "kind": kind, "exp": exp, "iat": datetime.now(timezone.utc), "jti": uuid.uuid4().hex}
    if email: payload["email"] = email
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def new_guest_token() -> tuple[str, Principal]:
    gid = f"guest:{uuid.uuid4().hex}"
    return make_token(gid, "guest", minutes=settings.GUEST_TOKEN_HOURS * 60), Principal(gid, "guest")


def principal_from_token(token: str) -> Principal:
    try:
        p = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM], options={"require": ["exp", "sub"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Your session has expired. Please sign in again.", headers={"WWW-Authenticate": "Bearer"})
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": "Bearer"})
    kind = p.get("kind", "user")                        # tokens issued before guest mode existed carry only `sub` (the e-mail)
    if kind not in ("user", "guest"): raise HTTPException(401, "Invalid credentials.")
    if kind == "guest" and not settings.GUEST_ENABLED: raise HTTPException(403, "Guest access is disabled.")
    return Principal(id=str(p["sub"]), kind=kind, email=p.get("email") or (p["sub"] if kind == "user" else None))


def get_principal(authorization: str | None = Header(default=None)) -> Principal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in or continue as a guest to use Basrar.", headers={"WWW-Authenticate": "Bearer"})
    return principal_from_token(authorization.split(" ", 1)[1].strip())


# ---- tiny in-memory sliding-window rate limiter (per identity). Swap for Redis when running several workers.
_HITS: dict = defaultdict(deque)


def rate_limit(principal_id: str, bucket: str):
    limit, window = settings.RATE_LIMITS[bucket]
    now = time.time(); q = _HITS[(principal_id, bucket)]
    while q and now - q[0] > window: q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, f"Too many requests. Please wait a few minutes and try again.", headers={"Retry-After": str(int(window - (now - q[0])) + 1)})
    q.append(now)
