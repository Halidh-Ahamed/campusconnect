import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .config import CORS_ORIGINS, DEFAULT_UNIVERSITY_DOMAIN, DEFAULT_UNIVERSITY_NAME
from .db import SessionLocal
from .migrate import upgrade_to_head
from .models import University
from .routers import auth, hackathons, moderation, teams, users

logging.basicConfig(level=logging.INFO)



@asynccontextmanager
async def lifespan(_app):
    upgrade_to_head()  # versioned schema changes (Alembic) instead of create_all
    with SessionLocal() as db:
        if not db.scalar(select(University)):
            db.add(University(name=DEFAULT_UNIVERSITY_NAME, email_domain=DEFAULT_UNIVERSITY_DOMAIN))
            db.commit()
    yield


app = FastAPI(title="CampusConnect API", version="0.1.0", lifespan=lifespan,
              description="Find hackathon teammates at your university.")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, users.router, hackathons.router, teams.router, moderation.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}
