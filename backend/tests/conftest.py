import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="cc-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ.setdefault("AI_MODE", "tfidf")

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
