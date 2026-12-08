import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User

_ITER = 240_000
bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, _ITER)
    return f"pbkdf2${_ITER}${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, it, salt, h = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(dk.hex(), h)
    except ValueError:
        return False


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(email: str, code: str) -> str:
    """Keyed hash of a verification code: a leaked DB row doesn't reveal a usable code."""
    return hmac.new(settings.jwt_secret.encode(), f"{email.lower()}:{code}".encode(), hashlib.sha256).hexdigest()


def code_matches(email: str, code: str, stored_hash: str | None) -> bool:
    return bool(stored_hash) and hmac.compare_digest(hash_code(email, code.strip()), stored_hash)


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=settings.jwt_expire_hours),
              "iss": settings.jwt_issuer}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if not creds:
        raise HTTPException(401, "Not authenticated")
    try:
        claims = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"],
                            issuer=settings.jwt_issuer, options={"require": ["exp", "iat", "iss", "sub"]})
        uid = int(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, uid)
    if not user or user.deleted_at:
        raise HTTPException(401, "User not found")
    if user.is_suspended:
        raise HTTPException(403, "This account is suspended. Contact your campus moderators.")
    return user


def verified_user(user: User = Depends(current_user)) -> User:
    if not user.is_verified:
        raise HTTPException(403, "Verify your university email first")
    return user


def admin_user(user: User = Depends(verified_user)) -> User:
    if not settings.is_admin_email(user.email):
        raise HTTPException(403, "Moderators only")
    return user
