import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from sqlalchemy import select

from . import ai
from .config import settings
from .db import SessionLocal
from .limits import limiter, rate_limit_handler
from .migrate import upgrade_to_head
from .models import University
from .routers import auth, hackathons, moderation, teams, users

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app):
    upgrade_to_head()  # versioned schema changes (Alembic) instead of create_all
    with SessionLocal() as db:
        # Ensure the configured university exists (production config can't be demo.edu, see config.py)
        if not db.scalar(select(University).where(University.email_domain == settings.university_domain)):
            db.add(University(name=settings.university_name, email_domain=settings.university_domain))
            db.commit()
    logging.getLogger("campusconnect").info("AI ready: %s", ai.warm_up())
    yield


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def create_app() -> FastAPI:
    prod = settings.is_production
    # Interactive API docs are handy locally but are free reconnaissance in production
    application = FastAPI(title="CampusConnect API", version="0.2.0", lifespan=lifespan,
                          description="Find hackathon teammates at your university.",
                          docs_url=None if prod else "/docs", redoc_url=None if prod else "/redoc",
                          openapi_url=None if prod else "/openapi.json")
    application.state.limiter = limiter
    application.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    application.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                               allow_methods=["*"], allow_headers=["*"],
                               expose_headers=["X-Total-Count", "X-Request-ID"])

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        if prod:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    for r in (auth.router, users.router, hackathons.router, teams.router, moderation.router):
        application.include_router(r, prefix="/api")

    @application.get("/api/health")
    def health():
        return {"status": "ok", "ai": ai.ai_status()}

    return application


app = create_app()
