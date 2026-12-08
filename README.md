# 🤝 CampusConnect

**Find hackathon teammates at your own university.** Post your idea and the skills you need. Applicants are ranked by a transparent fit score. Accept someone, and only then do you both see each other's contact handle.

Portfolio project by a 2nd-year AI & DS student. React + FastAPI + PostgreSQL/SQLite + scikit-learn + sentence-transformers. Runs 100% free and locally, no paid APIs.

![Demo](docs/demo.gif)

<sub>Full-quality video: [docs/demo.mp4](docs/demo.mp4)</sub>

| Find teams, sorted by your fit | Why you fit (score breakdown) | Owner sees ranked applicants |
|---|---|---|
| ![](docs/screenshots/03-find-teams.png) | ![](docs/screenshots/04-team-fit.png) | ![](docs/screenshots/06-ranked-applicants.png) |
| **"Analyze idea" (zero-shot classifier)** | **Contact revealed after accept** | **Profile** |
| ![](docs/screenshots/05-analyze-idea.png) | ![](docs/screenshots/07-accepted-contact.png) | ![](docs/screenshots/02-profile.png) |

## Features

- **University-email sign-up** with a 6-digit code (only allowed email domains can join)
- **Profiles**: skills, interests, bio, optional GitHub username (top languages and repos, fetched by the server and cached so a campus doesn't hit GitHub's 60/hour limit)
- **Hackathons**: list and add upcoming events
- **Teams**: idea, required skills, open slots, apply-by date. Browse, filter, search, sort by fit, paginated
- **Complete your team**: owners see a small set of people who together cover the missing skills (greedy set cover)
- **Apply / accept / decline / withdraw**. No in-app chat: contact handles are revealed only to accepted members
- **Report & block**: blocked users don't see each other's teams or applications
- **Campus moderation**: moderators (`ADMIN_EMAILS`) review reports and can hide a team or suspend a user, reversibly
- **Delete my account**: personal data erased; teams and history stay consistent
- **Multi-university ready**: every tenant table carries `university_id`
- **Interaction log**: every view/apply/accept/reject is stored with the score at that time. This is the future training set for a learned recommender

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React + Vite SPA]
  end
  subgraph API[FastAPI]
    AUTH[auth: register / verify / JWT]
    TEAMS[teams, applications, hackathons]
    MOD[reports, blocks]
    AI[ai.py: zero-shot classifier, fit score, skill gap]
  end
  EMB[(MiniLM embeddings<br/>or TF-IDF fallback)]
  DB[(PostgreSQL / SQLite)]
  GH[GitHub public API]
  UI -- JSON + Bearer JWT --> AUTH & TEAMS & MOD
  TEAMS --> AI --> EMB
  AUTH & TEAMS & MOD --> DB
  UI -- languages & repos --> GH
  TEAMS -- events --> DB
```

## Database schema

```mermaid
erDiagram
  UNIVERSITY ||--o{ USER : has
  UNIVERSITY ||--o{ HACKATHON : hosts
  HACKATHON ||--o{ TEAM : has
  USER ||--o{ TEAM : owns
  TEAM ||--o{ TEAM_MEMBER : has
  USER ||--o{ TEAM_MEMBER : is
  TEAM ||--o{ APPLICATION : receives
  USER ||--o{ APPLICATION : sends
  USER ||--o{ BLOCK : blocks
  USER ||--o{ REPORT : files
  USER ||--o{ EVENT : generates
  UNIVERSITY { int id string name string email_domain }
  USER { int id int university_id string email bool is_verified json skills json interests string github_username string contact_handle }
  HACKATHON { int id int university_id string name date start_date date end_date }
  TEAM { int id int university_id int hackathon_id int owner_id json required_skills int slots_open date deadline string domain string tech_category string status }
  TEAM_MEMBER { int team_id int user_id string role }
  APPLICATION { int id int team_id int user_id string status string message }
  BLOCK { int blocker_id int blocked_id }
  REPORT { int id int reporter_id int target_user_id int target_team_id string reason }
  EVENT { int id int university_id int user_id int team_id string type json payload }
```

## How matching works

The fit score is **a transparent weighted formula, not a trained model**. There is no real interaction data yet to train one honestly.

```
fit = 0.5 × skill_coverage + 0.3 × semantic_similarity + 0.2 × interest_overlap      (shown as 0–100)
```

| Component | What it measures |
|---|---|
| **skill_coverage** | Share of the team's **missing** skills (required minus what current members already have) that the candidate lists. Skills are normalised through an alias table (`js`→JavaScript, `pytorch`→Deep Learning). If the candidate lists more than 8 skills, this is scaled by `8 / n_skills` (see bias check below). |
| **semantic_similarity** | Cosine similarity between embeddings of the candidate's bio+skills+interests and the team's name+description+needs (MiniLM, or TF-IDF fallback), rescaled to 0–1. |
| **interest_overlap** | Whether the candidate's interests appear in the team's text, domain or tech tags. |

Every component is shown in the UI ("why?"), so owners can disagree with the score instead of trusting a black box.

**Idea classifier ("✨ Analyze idea")**: embedding zero-shot. The idea text is compared to a short written description of each of 11 domains and 9 tech categories, and the closest wins. Suggested skills = typical skills for the predicted tech category + closest skill descriptions. If nothing matches well it says "low confidence" instead of guessing silently.

## Evaluation

Everything is reproducible: `cd backend && python -m eval.run_all` (writes `docs/results/` and refreshes this section).

**Classifier data**: [230 hackathon ideas](backend/eval/ideas.csv) labelled by hand with a domain and a tech category, following [written labelling rules](docs/LABELLING.md). Stratified split (seed 42): **90 dev / 140 test**. Label descriptions were tuned **only on dev**. Before tuning, zero-shot TF-IDF scored 48% (domain) / 47% (tech) top-1 on test; after dev-only tuning, see below. The supervised baselines are trained on the 90 dev ideas, which shows how far 8 examples per class gets you.

**Matching data**: synthetic. 30 teams × 40 candidates × 3 seeds with controlled ground-truth grades (0–3) and noise: alias spellings, skills mentioned only in the bio, random extra skills. Relevant = grade ≥ 2.

<!-- results:start -->
#### Idea classifier

Held-out test set: **140 ideas** (dev: 90). Generated by `python -m eval.classifier_eval`.


##### Domain (11 classes)

| Method | Top-1 | Top-3 | Macro-F1 |
|---|---|---|---|
| majority | 9% | 28% | 0.02 |
| zeroshot-tfidf | 63% | 81% | 0.64 |
| zeroshot-minilm | 77% | 96% | 0.77 |
| logreg-tfidf | 19% | 51% | 0.21 |
| logreg-minilm | 61% | 89% | 0.61 |

Most common mistakes (zeroshot-minilm): Healthcare → Social Impact / Accessibility (4); Cybersecurity → Education (2); Environment / Sustainability → Mobility / Smart City (2); Social Impact / Accessibility → Mobility / Smart City (2); Agriculture → Environment / Sustainability (1)

##### Tech (9 classes)

| Method | Top-1 | Top-3 | Macro-F1 |
|---|---|---|---|
| majority | 11% | 42% | 0.02 |
| zeroshot-tfidf | 67% | 81% | 0.69 |
| zeroshot-minilm | 72% | 87% | 0.73 |
| logreg-tfidf | 40% | 76% | 0.39 |
| logreg-minilm | 54% | 86% | 0.53 |

Most common mistakes (zeroshot-minilm): Machine Learning / AI → Web App (4); Mobile App → Web App (3); IoT / Hardware → Mobile App (3); Machine Learning / AI → Data / Analytics (2); Machine Learning / AI → Computer Vision (2)

#### Matching (synthetic)

30 teams × 40 candidates × 3 seeds. Relevant = grade ≥ 2. Generated by `python -m eval.matching_eval`. Embedding backend: `sentence-transformers/all-MiniLM-L6-v2`.

| Ranker | NDCG@5 | NDCG@10 | Precision@5 |
|---|---|---|---|
| random | 0.242 | 0.295 | 0.29 |
| skill-overlap count | 0.915 | 0.939 | 0.99 |
| weighted score (app) | 0.977 | 0.973 | 0.99 |
| skill-gap coverage only | 0.938 | 0.953 | 0.99 |

##### Bias check: does listing more skills inflate the score?

Mean fit score (0-100) for the same candidate after adding k skills the team does not need:

| Candidate | k=0 | k=3 | k=6 | k=10 |
|---|---|---|---|---|
| irrelevant candidate | 13.3 | 18.8 | 20.0 | 20.0 |
| strong candidate | 89.7 | 88.7 | 78.4 | 66.1 |

A 'skill stuffer' listing 15 of the 19 known skills (no interests) scores higher than **53%** of a typical candidate pool.

<!-- results:end -->

### What the results do and don't show
- **Synthetic matching is easy by construction.** Grades come from the same kind of signal the ranker uses, so high NDCG shows the scorer recovers fit through noise and aliases. It does **not** show that matched people work well together. Only real accept/decline data (being logged in `events`) can show that.
- **Bias found and reduced:** without a breadth penalty, a profile that lists 15 of the 19 known skills outranked 76% of candidates. Scaling skill coverage by `8/n_skills` above 8 skills cut that to 61% with no NDCG loss. Trade-off: genuine generalists with many unrelated skills lose a few points. Verified skills (e.g. from GitHub languages) would be a better long-term fix.
- **230 ideas written by one person** is small and may share that person's phrasing. Treat the numbers as a sanity check, not a benchmark.

### Human-judged eval and "Complete your team"
- **Human eval kit** ([eval/human](backend/eval/human)): 30 realistic team scenarios × 10 candidates = 300 pairs, scores hidden. 2–3 people grade each pair 0–3 using [GUIDELINES.md](backend/eval/human/GUIDELINES.md). `python -m eval.human.score_human_eval` reports agreement (quadratic-weighted Cohen's κ) and NDCG@5 / P@5 of each ranker against the mean human grade. This decides the breadth penalty (cap / none / soft), so it isn't tuned on synthetic data again.
- **Complete your team**: owners also see a small *set* of people who together cover the skill gap (greedy set cover: pick whoever covers the most of what's still missing, repeat). On the hand-written scenarios, a pair chosen this way covers **100%** of the gap versus **83%** for the top-2 individual matches, and it never did worse ([results](docs/results/complete_team.md)). It knows nothing about personality or availability; it's a shortlist.

## Run it locally (macOS)

Needs Python 3.11+ and Node 18+ (`brew install python node`).

```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -r requirements-ai.txt      # optional: MiniLM embeddings (~90 MB download on first use)
python -m scripts.seed                  # demo data: 7 students, 2 hackathons, 3 teams
uvicorn app.main:app --reload           # API on http://localhost:8000  (docs: /docs)

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                             # app on http://localhost:5173
```

Log in as `asha@demo.edu` / `password123`, or sign up with any `@demo.edu` email (locally the verification code is printed in the API terminal; in production it's emailed via SMTP). To use your real university, set `UNIVERSITY_NAME` and `UNIVERSITY_DOMAIN` before the first start (see `backend/.env.example`).

### Tests

| Suite | Command | What it covers |
|---|---|---|
| Backend (96 tests, 95% line coverage) | `cd backend && pytest -q --cov=app` | API flows, auth and lock-out, tenant isolation on every id route, accept race, query counts, pagination, moderation, account deletion, scoring maths |
| Same suite on Postgres | `TEST_DATABASE_URL=postgresql://user:pass@localhost/cc_test pytest -q` | Production database behaviour (the database is wiped) |
| Frontend unit (Vitest) | `cd frontend && npm test` | API client (401 logout, totals, errors), score display, keyboard skill input, report form |
| End-to-end (Playwright) | `cd frontend && npx playwright install chromium && npm run test:e2e` | Real backend + UI: apply, accept, contacts revealed; report, moderator hides team |

GitHub Actions runs all of them on every push (`.github/workflows/ci.yml`): backend on SQLite and Postgres, frontend lint + unit tests + build, then the end-to-end job.

### Database migrations (Alembic)

The schema is versioned in `backend/migrations/versions/`. The API applies pending migrations automatically on startup (free hosts have no shell), and `python -m scripts.seed` does the same. After changing `app/models.py`:

```bash
cd backend
alembic revision --autogenerate -m "describe the change"   # review the generated file!
alembic upgrade head
```

`tests/test_migrations.py` fails if the models and migrations drift apart.

## Security

University-email verification with hashed, expiring, attempt-limited codes; rate limits and login lock-out; fail-closed production config; tenant isolation enforced by tests. Design and trade-offs: **[docs/SECURITY.md](docs/SECURITY.md)**.

## Deploy for free

Neon (Postgres) + Render (API) + Vercel (frontend). Step by step: **[docs/DEPLOY.md](docs/DEPLOY.md)**. `render.yaml` is included.

## Testing with real students

Test script, metrics to record and a ready-to-copy feedback form: **[docs/STUDENT_TESTING.md](docs/STUDENT_TESTING.md)**.

## Project structure

```
backend/
  app/            FastAPI app: models, schemas, routers, ai.py (classifier + fit score)
  eval/           ideas.csv (230 labelled), classifier_eval.py, matching_eval.py, run_all.py,
                  embedding_benchmark.py, complete_team_eval.py, human/ (human-judged eval kit)
  scripts/        seed, export_events
  tests/          API, isolation, concurrency, moderation tests
frontend/src/     React pages + components (+ *.test.jsx)
frontend/e2e/     Playwright end-to-end tests
docs/             screenshots, demo, results, DEPLOY, STUDENT_TESTING, LABELLING
render.yaml       Render blueprint
```

## Roadmap

- Learning-to-rank on the `events` log once there's real data, compared against this weighted baseline
- Verified skills from GitHub languages; NLP skill extraction from bios
- Email notifications for applications and decisions
- Decide the breadth penalty from the human-labelled pairs (`backend/eval/human`)
