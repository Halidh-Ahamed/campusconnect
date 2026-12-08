"""
Registration, email verification and login.

Verification rules (see docs/SECURITY.md):
- the 6-digit code is stored only as an HMAC, expires after VERIFY_CODE_TTL_MINUTES,
  and is invalidated after VERIFY_MAX_ATTEMPTS wrong guesses
- a new code can be requested after RESEND_COOLDOWN_SECONDS, at most RESEND_MAX_PER_HOUR per hour
- registering again with an UNVERIFIED email sends a fresh code; the new password only takes
  effect once that code is verified (so nobody can hijack a pending sign-up)
"""
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..email import send_verification
from ..events import log_event
from ..limits import LOGIN, REGISTER, RESEND, VERIFY, limiter
from ..models import University, User, now
from ..schemas import LoginIn, RegisterIn, ResendIn, TokenOut, VerifyIn
from ..security import code_matches, create_token, hash_code, hash_password, new_code, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

SENT_MSG = "If that address can sign up, a 6-digit code has been sent to it."


def _issue_code(user: User, tasks: BackgroundTasks) -> None:
    """Create, store (hashed) and email a new code, enforcing cooldown and hourly cap."""
    t = now()
    if user.verify_sent_at and (t - user.verify_sent_at).total_seconds() < settings.resend_cooldown_seconds:
        wait = settings.resend_cooldown_seconds - int((t - user.verify_sent_at).total_seconds())
        raise HTTPException(429, f"Please wait {wait}s before requesting another code.")
    if not user.code_window_start or t - user.code_window_start > timedelta(hours=1):
        user.code_window_start, user.codes_sent_in_window = t, 0
    if user.codes_sent_in_window >= settings.resend_max_per_hour:
        raise HTTPException(429, "Too many codes requested. Try again in an hour.")
    code = new_code()
    user.verify_code_hash = hash_code(user.email, code)
    user.verify_expires_at = t + timedelta(minutes=settings.verify_code_ttl_minutes)
    user.verify_attempts = 0
    user.verify_sent_at = t
    user.codes_sent_in_window += 1
    tasks.add_task(send_verification, user.email, code)  # sent after the response


@router.post("/register")
@limiter.limit(REGISTER)
def register(request: Request, body: RegisterIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email = body.email.lower()
    domain = email.split("@", 1)[1]
    uni = db.scalar(select(University).where(University.email_domain == domain))
    if not uni:
        raise HTTPException(400, f"'{domain}' is not a supported university email domain")
    user = db.scalar(select(User).where(User.email == email))
    if user and user.is_verified:
        raise HTTPException(409, "Email already registered. Log in instead.")
    if user:  # pending sign-up: new code; new password applies only after verification
        user.pending_password_hash = hash_password(body.password)
        user.name = body.name
    else:
        user = User(email=email, name=body.name, password_hash=hash_password(body.password), university_id=uni.id)
        db.add(user)
        db.flush()
        log_event(db, "register", uni.id, user.id)
    _issue_code(user, tasks)
    db.commit()
    return {"message": SENT_MSG}


@router.post("/resend")
@limiter.limit(RESEND)
def resend(request: Request, body: ResendIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user and not user.is_verified:
        _issue_code(user, tasks)  # may raise 429 (cooldown); that only reveals what the caller just did
        db.commit()
    return {"message": SENT_MSG}  # same answer whether or not the account exists


@router.post("/verify", response_model=TokenOut)
@limiter.limit(VERIFY)
def verify(request: Request, body: VerifyIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or user.is_verified or not user.verify_code_hash:
        raise HTTPException(400, "Invalid or expired code. Request a new one.")
    if user.verify_expires_at is None or now() > user.verify_expires_at:
        raise HTTPException(400, "Code expired. Request a new one.")
    if user.verify_attempts >= settings.verify_max_attempts:
        raise HTTPException(400, "Too many wrong attempts. Request a new code.")
    if not code_matches(user.email, body.code, user.verify_code_hash):
        user.verify_attempts += 1
        db.commit()
        left = settings.verify_max_attempts - user.verify_attempts
        raise HTTPException(400, f"Invalid code. {left} attempt(s) left." if left else
                            "Too many wrong attempts. Request a new code.")
    user.is_verified = True
    user.verify_code_hash = user.verify_expires_at = None
    if user.pending_password_hash:
        user.password_hash, user.pending_password_hash = user.pending_password_hash, None
    db.commit()
    return TokenOut(access_token=create_token(user.id))


@router.post("/login", response_model=TokenOut)
@limiter.limit(LOGIN)
def login(request: Request, body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user:
        raise HTTPException(401, "Wrong email or password")
    t = now()
    password_ok = verify_password(body.password, user.password_hash)  # always hashed: same timing when locked
    if user.login_locked_until and t < user.login_locked_until:
        # Same message as a wrong password, so a lock doesn't confirm the account exists
        raise HTTPException(401, "Wrong email or password")
    if not password_ok:
        window = timedelta(minutes=settings.login_lockout_minutes)
        if not user.first_failed_login_at or t - user.first_failed_login_at > window:
            user.first_failed_login_at, user.failed_logins = t, 0
        user.failed_logins += 1
        if user.failed_logins >= settings.login_max_failures:
            user.login_locked_until = t + window
            user.failed_logins, user.first_failed_login_at = 0, None
        db.commit()
        raise HTTPException(401, "Wrong email or password")
    user.failed_logins, user.first_failed_login_at, user.login_locked_until = 0, None, None
    db.commit()
    if not user.is_verified:
        raise HTTPException(403, "Verify your university email first")
    if user.is_suspended:
        raise HTTPException(403, "This account is suspended. Contact your campus moderators.")
    return TokenOut(access_token=create_token(user.id))


@router.get("/universities")
def universities(db: Session = Depends(get_db)):
    return [{"id": u.id, "name": u.name, "email_domain": u.email_domain} for u in db.scalars(select(University))]
