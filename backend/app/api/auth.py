"""Authentication: register + e-mail verification, login with lock-out, password reset, and limited guest sessions.

Security properties:
  * one-time codes are random (secrets), stored only as an HMAC, expire after 15 minutes and allow 5 attempts;
  * the account is created together with its code and removed again if the e-mail cannot be sent (no orphan, unverifiable accounts);
  * login is locked for 15 minutes after 5 failures; unknown e-mails cost the same time as known ones;
  * password reset never reveals whether an e-mail is registered;
  * tokens are signed with a secret from the environment and carry the identity kind (user | guest)."""
import hashlib
import hmac
import logging
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
import os

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import settings
from app.core.database import get_db
from app.core.principal import Principal, get_principal, make_token, new_guest_token, rate_limit
from app.core.security import MAX_PASSWORD_BYTES, get_password_hash, verify_password
from app.models.auth import LoginAttempt, OneTimeCode
from app.models.user import User

log = logging.getLogger("basrar")
router = APIRouter(prefix="/auth", tags=["Authentication"])

def _now() -> datetime:
    """Naive UTC now (the database stores naive UTC); replaces the deprecated _now()."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


CODE_TTL = timedelta(minutes=15)
MAX_CODE_ATTEMPTS = 5
MAX_LOGIN_FAILURES = 5
LOCKOUT = timedelta(minutes=15)
_DUMMY_HASH = get_password_hash("basrar-timing-equaliser")


def _smtp():
    return os.getenv("SMTP_SERVER", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", 587)), os.getenv("SENDER_EMAIL"), os.getenv("SENDER_PASSWORD")


# ---------------------------------------------------------------------------------------------------- schemas
class UserRegister(BaseModel):
    username: str = Field(..., min_length=2, max_length=60)
    email: EmailStr
    password: str
    lang: str | None = "en"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class VerifyCodeRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)


class EmailRequest(BaseModel):
    email: EmailStr
    lang: str | None = "en"


class ResetPassword(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)
    new_password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str | None = None
    email: str | None = None
    kind: str = "user"


# ---------------------------------------------------------------------------------------------------- helpers
def _ar(lang) -> bool:
    return str(lang or "en").lower().startswith("ar")


def _norm(email: str) -> str:
    return email.strip().lower()


def _find_user(db: Session, email: str):
    return db.query(User).filter(func.lower(User.email) == _norm(email)).first()


def validate_password(pw: str, email: str, ar: bool):
    problems = []
    if len(pw) < 8: problems.append("كلمة المرور يجب ألا تقل عن 8 أحرف" if ar else "Password must be at least 8 characters")
    if len(pw.encode("utf-8")) > MAX_PASSWORD_BYTES: problems.append("كلمة المرور طويلة جدًا" if ar else "Password is too long (72 bytes maximum)")
    if not (re.search(r"[A-Za-z\u0600-\u06FF]", pw) and re.search(r"\d", pw)): problems.append("يجب أن تحتوي على أحرف وأرقام" if ar else "Password must contain letters and numbers")
    if pw.lower() == email.lower(): problems.append("لا يمكن أن تطابق كلمة المرور بريدك" if ar else "Password must not equal your e-mail")
    if problems: raise HTTPException(400, "؛ ".join(problems) if ar else "; ".join(problems))


def _hash_code(email: str, purpose: str, code: str) -> str:
    return hmac.new(settings.JWT_SECRET.encode(), f"{_norm(email)}:{purpose}:{code}".encode(), hashlib.sha256).hexdigest()


def _issue_code(db: Session, email: str, purpose: str) -> str:
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.query(OneTimeCode).filter(OneTimeCode.email == _norm(email), OneTimeCode.purpose == purpose).delete()
    db.add(OneTimeCode(email=_norm(email), purpose=purpose, code_hash=_hash_code(email, purpose, code), expires_at=_now() + CODE_TTL))
    return code


def _check_code(db: Session, email: str, purpose: str, code: str, ar: bool):
    row = db.query(OneTimeCode).filter(OneTimeCode.email == _norm(email), OneTimeCode.purpose == purpose).first()
    bad = HTTPException(400, "الرمز غير صحيح أو منتهي الصلاحية" if ar else "Invalid or expired code")
    if not row or row.expires_at < _now() or row.attempts >= MAX_CODE_ATTEMPTS:
        raise bad
    if not hmac.compare_digest(row.code_hash, _hash_code(email, purpose, code.strip())):
        row.attempts += 1; db.commit()
        raise bad
    db.delete(row)


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    server, port, sender, password = _smtp()
    if not sender or not password:
        if settings.IS_PROD:
            log.error("SMTP is not configured; cannot send e-mail in production")
            return False
        log.warning("SMTP not configured (development): e-mail to %s -> %s | %s", to_email, subject, body_text.replace("\n", " "))
        return True
    try:
        msg = MIMEMultipart()
        msg["From"] = formataddr((str(Header("Basrar AI", "utf-8")), sender)); msg["To"] = to_email; msg["Subject"] = subject
        msg.attach(MIMEText(body_text, "plain", "utf-8"))
        with smtplib.SMTP(server, port, timeout=15) as s:
            s.starttls(); s.login(sender, password); s.sendmail(sender, to_email, msg.as_string())
        return True
    except Exception as e:
        log.error("SMTP error: %s", type(e).__name__)
        return False


def _verification_mail(username, code, ar):
    if ar:
        return "رمز تفعيل حسابك في منصة بصرار (Basrar AI)", f"مرحباً {username}،\n\nرمز التحقق الخاص بك هو: {code}\nينتهي خلال 15 دقيقة. إن لم تطلبه فتجاهل هذه الرسالة."
    return "Your Basrar AI verification code", f"Hello {username},\n\nYour verification code is: {code}\nIt expires in 15 minutes. If you did not request it, ignore this message."


def _reset_mail(code, ar):
    if ar:
        return "إعادة تعيين كلمة المرور في بصرار", f"رمز إعادة تعيين كلمة المرور: {code}\nينتهي خلال 15 دقيقة. إن لم تطلبه فتجاهل هذه الرسالة."
    return "Reset your Basrar AI password", f"Your password reset code is: {code}\nIt expires in 15 minutes. If you did not request it, ignore this message."


def _ip(request: Request) -> str:
    return f"ip:{request.client.host if request.client else 'unknown'}"


def _token_for(user: User) -> Token:
    return Token(access_token=make_token(_norm(user.email), "user", email=_norm(user.email)), username=user.username, email=_norm(user.email))


# ---------------------------------------------------------------------------------------------------- routes
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(user_data: UserRegister, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth")
    ar = _ar(user_data.lang); email = _norm(user_data.email)
    validate_password(user_data.password, email, ar)
    existing = _find_user(db, email)
    if existing and existing.is_verified:
        raise HTTPException(400, "البريد الإلكتروني مسجل مسبقاً" if ar else "Email already registered")
    if existing:       # registered earlier but never verified: refresh the password and send a new code instead of locking the e-mail forever
        existing.username = user_data.username; existing.hashed_password = get_password_hash(user_data.password); user = existing; created = False
    else:
        user = User(username=user_data.username, email=email, hashed_password=get_password_hash(user_data.password)); db.add(user); created = True
    code = _issue_code(db, email, "verify")
    db.flush()
    subject, body = _verification_mail(user.username, code, ar)
    if not send_email(email, subject, body):
        db.rollback()          # nothing is kept: no account that can never be verified
        raise HTTPException(503, "تعذّر إرسال رسالة التحقق. حاول مرة أخرى لاحقًا." if ar else "We could not send the verification e-mail. Please try again shortly.")
    db.commit()
    return {"message": "Verification code sent successfully", "email": email}


@router.post("/resend-code")
def resend_code(data: EmailRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth"); ar = _ar(data.lang)
    user = _find_user(db, data.email)
    if user and not user.is_verified:
        code = _issue_code(db, data.email, "verify"); subject, body = _verification_mail(user.username, code, ar)
        if not send_email(_norm(data.email), subject, body):
            db.rollback(); raise HTTPException(503, "We could not send the e-mail. Please try again shortly.")
        db.commit()
    return {"message": "If the account exists and is not yet verified, a new code was sent."}


@router.post("/verify-code")
def verify_code(data: VerifyCodeRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth")
    _check_code(db, data.email, "verify", data.code, False)
    user = _find_user(db, data.email)
    if not user:
        raise HTTPException(400, "Invalid or expired code")
    user.is_verified = True
    db.commit()
    t = _token_for(user)
    return {**t.model_dump(), "message": "Account verified successfully"}


def _attempt_row(db: Session, email: str) -> LoginAttempt:
    row = db.get(LoginAttempt, _norm(email))
    if not row:
        row = LoginAttempt(email=_norm(email), failures=0); db.add(row)
    return row


@router.post("/login", response_model=Token)
def login_user(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth")
    row = _attempt_row(db, credentials.email)
    if row.locked_until and row.locked_until > _now():
        minutes = int((row.locked_until - _now()).total_seconds() // 60) + 1
        raise HTTPException(429, f"Too many failed attempts. Try again in {minutes} minute(s).", headers={"Retry-After": str(minutes * 60)})
    user = _find_user(db, credentials.email)
    ok = verify_password(credentials.password, user.hashed_password if user else _DUMMY_HASH) and user is not None   # same cost for unknown e-mails
    if not ok:
        row.failures += 1; row.updated_at = _now()
        if row.failures >= MAX_LOGIN_FAILURES:
            row.locked_until = _now() + LOCKOUT; row.failures = 0
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password", headers={"WWW-Authenticate": "Bearer"})
    row.failures = 0; row.locked_until = None; db.commit()
    if not user.is_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is not verified. Please verify your email first.", headers={"WWW-Authenticate": "Bearer"})
    return _token_for(user)


@router.post("/forgot-password")
def forgot_password(data: EmailRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth"); ar = _ar(data.lang)
    user = _find_user(db, data.email)
    if user and user.is_verified:
        code = _issue_code(db, data.email, "reset"); db.commit()
        subject, body = _reset_mail(code, ar)
        send_email(_norm(data.email), subject, body)
    # identical answer whether or not the e-mail is registered: no account enumeration
    return {"message": "If this e-mail is registered, a reset code has been sent."}


@router.post("/reset-password")
def reset_password(data: ResetPassword, request: Request, db: Session = Depends(get_db)):
    rate_limit(_ip(request), "auth")
    validate_password(data.new_password, data.email, False)
    _check_code(db, data.email, "reset", data.code, False)
    user = _find_user(db, data.email)
    if not user or not user.is_verified:
        raise HTTPException(400, "Invalid or expired code")
    user.hashed_password = get_password_hash(data.new_password)
    row = db.get(LoginAttempt, _norm(data.email))
    if row: row.failures = 0; row.locked_until = None
    db.commit()
    return {"message": "Password updated. You can now sign in."}


@router.get("/guest-info")
def guest_info():
    """Public: lets the sign-in screen show the real guest limits (or hide the button when guest mode is off)."""
    return {"enabled": settings.GUEST_ENABLED, "max_analyses": settings.GUEST_MAX_ANALYSES, "max_upload_mb": settings.GUEST_MAX_UPLOAD_MB,
            "retention_hours": settings.GUEST_RETENTION_HOURS, "user_retention_days": settings.USER_RETENTION_DAYS}


@router.post("/guest", response_model=Token)
def guest_session(request: Request):
    """A real, limited, server-enforced guest identity (see settings.GUEST_*): small uploads, few analyses, no saved history."""
    if not settings.GUEST_ENABLED:
        raise HTTPException(403, "Guest access is disabled. Please create an account.")
    rate_limit(_ip(request), "auth")
    token, p = new_guest_token()
    return Token(access_token=token, username="Guest", kind="guest")


@router.get("/me")
def me(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if p.is_guest:
        return {"kind": "guest", "username": "Guest", "email": None, "limits": {"analyses": settings.GUEST_MAX_ANALYSES, "upload_mb": settings.GUEST_MAX_UPLOAD_MB}}
    user = _find_user(db, p.email or "")
    if not user:
        raise HTTPException(401, "Invalid credentials.")
    return {"kind": "user", "username": user.username, "email": _norm(user.email)}