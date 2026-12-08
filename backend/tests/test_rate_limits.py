"""IP rate limits (slowapi) and per-account login lock-out (DB)."""
from datetime import datetime, timedelta

import pytest

from app.limits import limiter
from app.routers import auth as auth_router
from conftest import last_code


@pytest.fixture
def limits_on():
    limiter.reset()
    limiter.enabled = True
    yield
    limiter.enabled = False
    limiter.reset()


def make_verified(client, email, pw="password123"):
    client.post("/api/auth/register", json={"email": email, "password": pw, "name": "x"})
    client.post("/api/auth/verify", json={"email": email, "code": last_code(email)})


def test_login_ip_limit_returns_429(client, limits_on):
    codes = [client.post("/api/auth/login", json={"email": "nobody@demo.edu", "password": "wrongpass"}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_register_ip_limit(client, limits_on):
    codes = [client.post("/api/auth/register", json={"email": f"r{i}@demo.edu", "password": "password123",
                                                       "name": "r"}).status_code for i in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429


def test_classify_is_limited_per_user(client, limits_on):
    make_verified(client, "cl@demo.edu")
    tok = client.post("/api/auth/login", json={"email": "cl@demo.edu", "password": "password123"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    codes = [client.post("/api/ai/classify", headers=h, json={"text": "a chatbot for hospital patients"}).status_code
             for _ in range(21)]
    assert codes[:20] == [200] * 20 and codes[20] == 429


def test_account_locks_after_5_failures_then_recovers(client, monkeypatch):
    make_verified(client, "lock@demo.edu")
    t = {"now": datetime(2027, 1, 1, 9, 0)}
    monkeypatch.setattr(auth_router, "now", lambda: t["now"])
    login = lambda pw: client.post("/api/auth/login", json={"email": "lock@demo.edu", "password": pw})
    for _ in range(5):
        assert login("wrong-password").status_code == 401
    r = login("password123")  # correct password, but locked
    assert r.status_code == 401 and r.json()["detail"] == "Wrong email or password"
    t["now"] += timedelta(minutes=15, seconds=1)
    assert login("password123").status_code == 200


def test_failures_spread_out_do_not_lock(client, monkeypatch):
    make_verified(client, "slow@demo.edu")
    t = {"now": datetime(2027, 1, 1, 9, 0)}
    monkeypatch.setattr(auth_router, "now", lambda: t["now"])
    for _ in range(8):
        client.post("/api/auth/login", json={"email": "slow@demo.edu", "password": "wrong-password"})
        t["now"] += timedelta(minutes=4)  # < 5 failures in any 15-minute window... resets per window
    assert client.post("/api/auth/login", json={"email": "slow@demo.edu", "password": "password123"}).status_code == 200
