import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="cc-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ.setdefault("AI_MODE", "tfidf")
os.environ["RATE_LIMIT_ENABLED"] = "false"  # tests/test_rate_limits.py switches it on explicitly

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402


def fresh_db():
    engine.dispose()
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
