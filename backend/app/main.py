import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from sqlalchemy import select

from .config import CORS_ORIGINS, settings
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
    yield


app = FastAPI(title="CampusConnect API", version="0.1.0", lifespan=lifespan,
              description="Find hackathon teammates at your university.")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, users.router, hackathons.router, teams.router, moderation.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}
