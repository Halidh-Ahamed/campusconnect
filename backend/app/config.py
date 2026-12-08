import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./campusconnect.db")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me-in-production-please-32b")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))
# Default university used by the seed script and first-run setup
DEFAULT_UNIVERSITY_NAME = os.getenv("UNIVERSITY_NAME", "Demo University")
DEFAULT_UNIVERSITY_DOMAIN = os.getenv("UNIVERSITY_DOMAIN", "demo.edu")
# "dev": verification code is returned in the API response + printed to console (no email cost).
EMAIL_MODE = os.getenv("EMAIL_MODE", "dev")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
# "auto" tries sentence-transformers, falls back to TF-IDF. "tfidf" forces the light mode.
AI_MODE = os.getenv("AI_MODE", "auto")
