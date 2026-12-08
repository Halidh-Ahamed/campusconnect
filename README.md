# 🤝 CampusConnect

Find hackathon teammates at your own university. Post your idea and the skills you need, get applicants **ranked by fit**, accept them, and only then swap contact handles.

Built as a portfolio project: **React + FastAPI + SQLAlchemy (SQLite / PostgreSQL) + scikit-learn + sentence-transformers**. Runs 100% free and locally. No paid APIs.

## Features

- **University-email sign-up** with a 6-digit verification code (only allowed email domains can join)
- **Profiles**: skills, interests, bio, optional GitHub username (shows top languages + repos via the free public GitHub API)
- **Hackathons**: list and add upcoming events
- **Teams**: post an idea with required skills, open slots and an apply-by date; browse, filter, search
- **Apply / accept / decline / withdraw**. No in-app chat: on accept, members see each other's contact handle
- **Report & block** basics (blocked users don't see each other's teams or applications)
- **Multi-university ready**: every tenant table has `university_id`

### The AI / data-science part (honest version)

| Feature | How it works |
|---|---|
| **Idea classifier** ("✨ Analyze idea") | Embeds the description and compares it to short hand-written descriptions of 11 domains and 9 tech categories (embedding zero-shot). Suggests skills from the top category plus the closest skill descriptions. No training data needed. |
| **Candidate ranking** | A transparent weighted score, **not** a learned model: `0.5 × skill coverage + 0.3 × profile↔idea similarity + 0.2 × interest overlap`. Skill coverage is measured against the team's *skill gap* (what current members don't already have). Every component is shown in the UI ("why?"). |
| **Skill-gap view** | Which required skills the current team still lacks. |
| **Interaction log** | Every register / view / apply / accept / reject / withdraw is stored in `events` with the score snapshot, ready to train a real recommender later (`python -m scripts.export_events`). |

Embeddings: `sentence-transformers/all-MiniLM-L6-v2` (free, ~90 MB, runs fine on an M-series Mac CPU). If it isn't installed or can't download, the app automatically falls back to TF-IDF.

**Evaluation** (`python -m scripts.eval_classifier`, 20 hand-labelled ideas, a smoke test not a benchmark): TF-IDF fallback gets **65% top-1 / 90% top-3** domain accuracy. Run it with MiniLM installed to compare.

## Run it locally (macOS)

Needs Python 3.11+ and Node 18+ (`brew install python node`).

```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -r requirements-ai.txt      # optional: better AI (downloads ~90 MB model on first use)
python -m scripts.seed                  # demo data: 7 students, 2 hackathons, 3 teams
uvicorn app.main:app --reload           # API on http://localhost:8000  (docs: /docs)

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                             # app on http://localhost:5173
```

Log in as a demo student, e.g. `asha@demo.edu` / `password123`, or sign up with any `@demo.edu` email. In dev mode the verification code is shown on screen and printed in the API terminal.

**Use your real university:** set `UNIVERSITY_NAME` and `UNIVERSITY_DOMAIN` (e.g. `myuni.ac.in`) before the first start. See `backend/.env.example`.

### Tests

```bash
cd backend && pytest -q
```

## Project structure

```
backend/
  app/
    main.py            FastAPI app, CORS, DB init
    models.py          SQLAlchemy models (all with university_id)
    ai.py              classifier, fit score, skill gap
    routers/           auth, users, hackathons, teams (+applications, AI), moderation
  scripts/             seed, export_events, eval_classifier
  tests/               end-to-end API tests
frontend/
  src/pages/           Auth, Teams, TeamDetail, CreateTeam, Hackathons, Dashboard, Profile
  src/components/ui.jsx  chips, score badge + breakdown, skill input, report/block
```

## Free hosting options

Free tiers change often, so check each provider's current limits before relying on them.

- **Frontend → Vercel or Netlify** (free hobby plans). Root dir `frontend`, build `npm run build`, output `dist`. Set `VITE_API_URL` to your API URL. `vercel.json` handles page refreshes.
- **Backend → Render (free web service) or Koyeb.** Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Free instances usually sleep when idle and have little RAM, so set `AI_MODE=tfidf` there (torch is too big). Set `CORS_ORIGINS` to your frontend URL and a long random `JWT_SECRET`.
- **Database → Neon or Supabase** free Postgres. Set `DATABASE_URL=postgresql+psycopg://...`. Don't use SQLite on hosts with throwaway disks.
- **Real verification emails**: the app prints codes (`EMAIL_MODE=dev`). For production, plug a free-tier SMTP/email API into `routers/auth.py` and set `EMAIL_MODE=prod` so the code isn't returned in the response.

## Roadmap

- Train a learning-to-rank model on the `events` log once there's real data (compare against the weighted baseline)
- NLP tagging of skills from free-text bios
- Admin page for reports; email notifications
- Alembic migrations; more universities (domains table already supports it)
