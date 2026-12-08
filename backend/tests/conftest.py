import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="cc-tests-"))
# Default: a throwaway SQLite file. Set TEST_DATABASE_URL to run the same suite on Postgres
# (production's database); CI does both. The Postgres database is wiped between modules.
PG_URL = os.environ.get("TEST_DATABASE_URL")
os.environ["DATABASE_URL"] = PG_URL or f"sqlite:///{_TMP / 'test.db'}"
os.environ.setdefault("AI_MODE", "tfidf")
os.environ["RATE_LIMIT_ENABLED"] = "false"  # tests/test_rate_limits.py switches it on explicitly

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402


def fresh_db():
    engine.dispose()
    if PG_URL:
        from sqlalchemy import text
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        engine.dispose()
        return
    db = _TMP / "test.db"
    if db.exists():
        db.unlink()


@pytest.fixture(scope="module")
def client():
    fresh_db()
    with TestClient(app) as c:  # startup runs Alembic migrations
        yield c
    fresh_db()


def last_code(email: str) -> str:
    """The most recent verification code 'emailed' (console backend) to `email`."""
    import re

    from app import email as mail
    for msg in reversed(mail.sent):
        if msg["To"] == email:
            return re.search(r"\b(\d{6})\b", msg.get_content()).group(1)
    raise AssertionError(f"no email sent to {email}")
