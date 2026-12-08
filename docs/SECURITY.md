# Security design (Milestone 1)

What protects what, and the trade-offs I chose. Code references are to `backend/app/`.

## Sign-up proves you own a university email
- Only domains in `universities.email_domain` can register (`routers/auth.py:register`).
- A 6-digit code is emailed via SMTP (`email.py`). The API never returns the code; in local dev it's printed to the terminal.
- **Codes are stored as HMAC-SHA256** (keyed with the server secret), so a database leak doesn't reveal live codes (`security.py:hash_code`). Compared in constant time.
- **Expiry 10 min, 5 wrong attempts per code.** The attempt counter is in the DB, so restarting the server doesn't reset it. Brute force: 5 guesses out of 1,000,000 per code = 0.0005% chance per code, and new codes are capped at 5/hour.
- **Resend**: 60 s cooldown, 5 codes/hour, and the same reply whether or not the email exists (no account enumeration).
- **Re-registering an unverified email** sends a new code, and the new password is held in `pending_password_hash` until that code is verified. Without this, an attacker could pre-register a victim's address and lock them out, or reset a pending sign-up's password.

## Login
- Passwords: PBKDF2-HMAC-SHA256, 240k iterations, random salt (`security.py`).
- Unverified accounts get **403, not a token**.
- **Per-account lock-out**: 5 failures within 15 min → 15 min lock, with the same "Wrong email or password" message. *Trade-off:* someone who knows your email can lock you out for 15 minutes; accepted because it caps password guessing at ~480/day per account and the impact is temporary.
- **Per-IP limits** (`limits.py`, slowapi, in-memory): login 10/min, register 5/h, verify 10/min, resend 10/h; per-user limits on AI classify, suggestions and reports. In-memory limits reset on restart, which is why the important counters (above) live in the DB.

## Tokens (JWT)
- HS256, 24 h expiry, `iat`/`iss`/`exp`/`sub` all required and checked (`security.py`).
- *Trade-off:* the token is kept in `localStorage`. httpOnly cookies would protect it from XSS, but the frontend (Vercel) and API (Render) are on different domains, which needs `SameSite=None` cookies **plus** CSRF protection. Short expiry, React's output escaping, and `http(s)`-only links reduce the XSS risk for now; cookies are a later improvement.

## Fail-closed configuration
`config.py` refuses to start in production with: the dev or a short JWT secret, console email, `localhost`/`*` CORS, `demo.edu`, or SQLite. A misconfigured deploy crashes loudly in the logs instead of running insecurely.

## Tenant isolation
Every query is scoped by `university_id`. Cross-university ids return **404, not 403**, so ids from other universities can't be probed. `tests/test_isolation.py` calls every id-taking route with another university's ids, and a meta-test fails if a new route is added without a case.

## Production hardening
Security headers (`nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, HSTS in production), API docs disabled in production, hackathon links must be `http(s)://`.

## Known gaps (later milestones)
- No admin moderation workflow yet (reports are stored but not reviewed in-app).
- Accept race condition on concurrent accepts (M3).
- Rate limits are per instance; multiple instances would need Redis.

## Moderation

- Moderators are the emails in `ADMIN_EMAILS` (comma-separated). It's config, not a database flag, so no API bug can promote someone. A moderator only sees reports from their own university.
- `GET /api/admin/reports`, then `POST /api/admin/reports/{id}/resolve` with `dismiss`, `hide_team` or `suspend_user`. Hidden teams disappear for everyone except their members. Suspended users get 403 on every request (including tokens issued earlier) and can't log in.
- Every action is reversible (`/admin/users/{id}/unsuspend`, `/admin/teams/{id}/unhide`) and logged in `events` as `admin_action`.
- Moderators can't suspend other moderators through the API.
