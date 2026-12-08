"""
Request rate limits (slowapi, in-memory). In-memory is fine for one free instance; limits reset
on restart, which is why verification attempts and login failures are ALSO counted in the DB.
Behind Render's proxy, uvicorn must run with --proxy-headers so the client IP is real.
"""
import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .config import settings


def user_or_ip(request: Request) -> str:
    """Per-user key for logged-in endpoints, falling back to the client IP."""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            claims = jwt.decode(auth[7:], settings.jwt_secret, algorithms=["HS256"], issuer=settings.jwt_issuer)
            return f"user:{claims['sub']}"
        except jwt.PyJWTError:
            pass
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(key_func=get_remote_address, key_style="endpoint", enabled=settings.rate_limit_enabled,
                  storage_uri="memory://")

# Limits in one place so they're easy to review and tune
LOGIN = "10/minute;50/hour"
REGISTER = "5/hour"
VERIFY = "10/minute"
RESEND = "10/hour"
CLASSIFY = "20/minute"
SUGGESTIONS = "30/minute"
GITHUB = "30/minute"
REPORTS = "10/hour"


def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse({"detail": f"Too many requests ({exc.detail}). Please slow down."}, status_code=429)
