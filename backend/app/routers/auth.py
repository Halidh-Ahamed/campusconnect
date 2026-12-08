import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..events import log_event
from ..models import University, User
from ..schemas import LoginIn, RegisterIn, TokenOut, VerifyIn
from ..security import create_token, hash_password, new_code, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("campusconnect.auth")


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    domain = email.split("@", 1)[1]
    uni = db.scalar(select(University).where(University.email_domain == domain))
    if not uni:
        raise HTTPException(400, f"'{domain}' is not a supported university email domain")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    code = new_code()
    user = User(email=email, name=body.name, password_hash=hash_password(body.password),
                university_id=uni.id, verify_code=code)
    db.add(user)
    db.flush()
    log_event(db, "register", uni.id, user.id)
    db.commit()
    # Zero-cost "email": print the code. Swap in a free SMTP provider later (see README).
    log.warning("Verification code for %s: %s", email, code)
    out = {"message": "Registered. Enter the 6-digit code sent to your university email."}
    if settings.email_backend == "console" and not settings.is_production:
        out["dev_code"] = code
    return out


@router.post("/verify", response_model=TokenOut)
def verify(body: VerifyIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or user.verify_code != body.code.strip():
        raise HTTPException(400, "Invalid code")
    user.is_verified, user.verify_code = True, None
    db.commit()
    return TokenOut(access_token=create_token(user.id))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    if not user.is_verified:
        raise HTTPException(403, "Verify your university email first")
    return TokenOut(access_token=create_token(user.id))


@router.get("/universities")
def universities(db: Session = Depends(get_db)):
    return [{"id": u.id, "name": u.name, "email_domain": u.email_domain} for u in db.scalars(select(University))]
