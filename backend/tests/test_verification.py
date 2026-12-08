"""Verification codes: hashed, expiring, limited attempts, resend cooldown/cap, safe re-register."""
from datetime import datetime, timedelta

import pytest

from app.db import SessionLocal
from app.models import User
from app.routers import auth as auth_router
from conftest import last_code

PW = "password123"


class Clock:
    def __init__(self):
        self.t = datetime(2027, 1, 1, 12, 0, 0)

    def __call__(self):
        return self.t

    def advance(self, **kw):
        self.t += timedelta(**kw)


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(auth_router, "now", c)
    return c


def register(client, email, pw=PW):
    return client.post("/api/auth/register", json={"email": email, "password": pw, "name": "x"})


def verify(client, email, code):
    return client.post("/api/auth/verify", json={"email": email, "code": code})


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


def test_code_is_stored_hashed(client, clock):
    register(client, "h@demo.edu")
    code = last_code("h@demo.edu")
    with SessionLocal() as db:
        u = db.query(User).filter_by(email="h@demo.edu").one()
        assert u.verify_code_hash and len(u.verify_code_hash) == 64 and code not in u.verify_code_hash


def test_expired_code_rejected(client, clock):
    register(client, "exp@demo.edu")
    code = last_code("exp@demo.edu")
    clock.advance(minutes=10, seconds=1)
    r = verify(client, "exp@demo.edu", code)
    assert r.status_code == 400 and "expired" in r.json()["detail"].lower()


def test_attempt_limit_invalidates_code(client, clock):
    register(client, "brute@demo.edu")
    code = last_code("brute@demo.edu")
    for i in range(5):
        assert verify(client, "brute@demo.edu", wrong(code)).status_code == 400
    r = verify(client, "brute@demo.edu", code)  # right code, but too late
    assert r.status_code == 400 and "too many" in r.json()["detail"].lower()
    # A fresh code works again
    clock.advance(seconds=61)
    assert client.post("/api/auth/resend", json={"email": "brute@demo.edu"}).status_code == 200
    assert verify(client, "brute@demo.edu", last_code("brute@demo.edu")).status_code == 200


def test_resend_cooldown_and_old_code_invalid(client, clock):
    register(client, "rs@demo.edu")
    old = last_code("rs@demo.edu")
    assert client.post("/api/auth/resend", json={"email": "rs@demo.edu"}).status_code == 429
    clock.advance(seconds=61)
    assert client.post("/api/auth/resend", json={"email": "rs@demo.edu"}).status_code == 200
    new = last_code("rs@demo.edu")
    if new != old:
        assert verify(client, "rs@demo.edu", old).status_code == 400
    assert verify(client, "rs@demo.edu", new).status_code == 200


def test_hourly_cap_on_codes(client, clock):
    register(client, "cap@demo.edu")  # code 1
    for _ in range(4):                 # codes 2-5
        clock.advance(seconds=61)
        assert client.post("/api/auth/resend", json={"email": "cap@demo.edu"}).status_code == 200
    clock.advance(seconds=61)
    assert client.post("/api/auth/resend", json={"email": "cap@demo.edu"}).status_code == 429
    clock.advance(hours=1)
    assert client.post("/api/auth/resend", json={"email": "cap@demo.edu"}).status_code == 200


def test_resend_does_not_reveal_accounts(client, clock):
    a = client.post("/api/auth/resend", json={"email": "nobody@demo.edu"})
    register(client, "someone@demo.edu")
    clock.advance(seconds=61)
    b = client.post("/api/auth/resend", json={"email": "someone@demo.edu"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()


def test_reregister_unverified_gets_new_code_and_password_applies_only_after_verify(client, clock):
    register(client, "re@demo.edu", "first-password")
    clock.advance(seconds=61)
    assert register(client, "re@demo.edu", "second-password").status_code == 200
    # Not verified yet: neither password logs in
    assert client.post("/api/auth/login", json={"email": "re@demo.edu", "password": "second-password"}).status_code == 401
    assert verify(client, "re@demo.edu", last_code("re@demo.edu")).status_code == 200
    assert client.post("/api/auth/login", json={"email": "re@demo.edu", "password": "second-password"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "re@demo.edu", "password": "first-password"}).status_code == 401


def test_verified_email_cannot_register_again(client, clock):
    register(client, "done@demo.edu")
    verify(client, "done@demo.edu", last_code("done@demo.edu"))
    assert register(client, "done@demo.edu").status_code == 409


def test_malformed_code_rejected_by_validation(client):
    assert verify(client, "x@demo.edu", "12ab56").status_code == 422
