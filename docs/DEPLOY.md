# Free deployment (≈30 minutes)

Stack: **Neon** (Postgres) → **Render** (FastAPI) → **Vercel** (React), with **Gmail SMTP** for verification emails. All free; free plans change, so check current limits.

Accounts needed (sign in with GitHub where possible): [neon.com](https://neon.com), [render.com](https://render.com), [vercel.com](https://vercel.com), and a Gmail account with 2-Step Verification.

> The API runs with `APP_ENV=production` and **refuses to start** if a setting is unsafe (weak `JWT_SECRET`, console email, `localhost` CORS, `demo.edu`, SQLite). Render's log will list exactly what to fix.

## 1. Gmail App Password (for sending codes)
1. Turn on 2-Step Verification on the Gmail account (Google Account → Security).
2. Google Account → Security → **App passwords** → create one named "CampusConnect". Copy the 16-letter password.
3. You'll use: `SMTP_USER` = the Gmail address, `SMTP_PASSWORD` = the app password, `EMAIL_FROM` = `CampusConnect <that address>`.

Gmail allows a few hundred messages a day, plenty for a campus pilot. Codes from a personal Gmail can land in spam: tell testers to check it. Brevo SMTP (300/day free) works with the same settings if you want to switch: change `SMTP_HOST`/`SMTP_USER`/`SMTP_PASSWORD`.

## 2. Database: Neon
Create a project (region near India if offered) and copy the connection string. `postgresql://...` works as-is (the app selects the psycopg 3 driver). Tables are created by Alembic migrations automatically when the API starts.

## 3. API: Render
1. New → **Blueprint** → pick the repo. Render reads `render.yaml`.
2. Fill the prompted values: `DATABASE_URL`, `UNIVERSITY_NAME`, `UNIVERSITY_DOMAIN`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `ADMIN_EMAILS` (your own university email, so you can moderate), optionally `GITHUB_TOKEN`, and `CORS_ORIGINS` (put your Vercel URL after step 4, then redeploy).
3. Check `https://<your-api>.onrender.com/api/health` → `"status":"ok"` and `"ai": {"backend": "minishlab/potion-base-8M", "degraded": false}`. If `degraded` is true, the reason says why the model didn't load (the app still works on the TF-IDF fallback). `/docs` is intentionally off in production.

Free web services sleep after ~15 min idle (~1 min to wake) and have **no shell**. There is no demo seeding in production: the seed script refuses to run there, by design. For demos with fake data, run locally.

## 4. Frontend: Vercel
1. Import the repo, **root directory `frontend`** (Vite).
2. Env vars: `VITE_API_URL=https://<your-api>.onrender.com`, optional `VITE_FEEDBACK_URL`.
3. Deploy, put the Vercel URL into Render's `CORS_ORIGINS`, redeploy the API.

## 5. Smoke test
Register with a real university email → the code arrives (check spam) → verify → create a team. Try 6 wrong codes → you must request a new one.

## Before a wider launch
Milestone 1 covers sign-up security. There is still **no admin view for reports** (planned), so keep the first pilot small and known.
