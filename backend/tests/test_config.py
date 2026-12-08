"""Production must fail closed on unsafe settings; JWTs must be strictly validated."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import DEV_JWT_SECRET, Settings, settings
from app.security import create_token

SAFE = dict(app_env="production", jwt_secret="x" * 40, email_backend="smtp", smtp_user="me@gmail.com",
            smtp_password="app-password", email_from="me@gmail.com", cors_origins="https://cc.vercel.app",
            university_domain="myuni.ac.in", database_url="postgresql://u:p@host/db")


def make(**overrides):
    return Settings(_env_file=None, **{**SAFE, **overrides})


def test_safe_production_config_loads_and_fixes_postgres_scheme():
    s = make()
    assert s.is_production
    assert s.sqlalchemy_url.startswith("postgresql+psycopg://")


@pytest.mark.parametrize("override, message", [
    ({"jwt_secret": DEV_JWT_SECRET}, "JWT_SECRET"),
    ({"jwt_secret": "short"}, "JWT_SECRET"),
    ({"email_backend": "console"}, "EMAIL_BACKEND"),
    ({"smtp_password": ""}, "SMTP_USER"),
    ({"cors_origins": "http://localhost:5173"}, "CORS_ORIGINS"),
    ({"cors_origins": "*"}, "CORS_ORIGINS"),
    ({"university_domain": "demo.edu"}, "UNIVERSITY_DOMAIN"),
    ({"database_url": "sqlite:///./x.db"}, "DATABASE_URL"),
])
def test_unsafe_production_config_refuses_to_start(override, message):
    with pytest.raises(ValueError, match=message):
        make(**override)


def test_development_defaults_load():
    s = Settings(_env_file=None)
    assert not s.is_production and s.email_backend == "console"


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_token_signed_with_wrong_secret_is_rejected(client):
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": "1", "iat": now, "exp": now + timedelta(hours=1), "iss": settings.jwt_issuer},
                        "attacker-secret-attacker-secret-1234", algorithm="HS256")
    assert client.get("/api/me", headers=_headers(forged)).status_code == 401


def test_expired_and_wrong_issuer_tokens_are_rejected(client):
    now = datetime.now(timezone.utc)
    expired = jwt.encode({"sub": "1", "iat": now - timedelta(hours=30), "exp": now - timedelta(hours=6),
                          "iss": settings.jwt_issuer}, settings.jwt_secret, algorithm="HS256")
    wrong_iss = jwt.encode({"sub": "1", "iat": now, "exp": now + timedelta(hours=1), "iss": "someone-else"},
                           settings.jwt_secret, algorithm="HS256")
    no_iat = jwt.encode({"sub": "1", "exp": now + timedelta(hours=1), "iss": settings.jwt_issuer},
                        settings.jwt_secret, algorithm="HS256")
    for tok in (expired, wrong_iss, no_iat):
        assert client.get("/api/me", headers=_headers(tok)).status_code == 401


def test_tokens_expire_after_24h_by_default():
    claims = jwt.decode(create_token(1), settings.jwt_secret, algorithms=["HS256"], issuer=settings.jwt_issuer)
    assert claims["exp"] - claims["iat"] == 24 * 3600
