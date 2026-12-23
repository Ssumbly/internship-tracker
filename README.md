# Internship Tracker

A full-stack web app for tracking internship applications through the whole pipeline — from a saved posting to an offer — with deadlines, notes, and a label for which tailored resume version was sent to each company.

Built as a portfolio project: a FastAPI + SQLAlchemy backend with JWT auth, and a React + TypeScript single-page frontend.

## Features

- **Accounts & auth** — register / log in with JWT bearer tokens; every application is private to its owner
- **Application CRUD** — company, role, location, job URL, deadline, notes, and tailored resume version
- **Status pipeline** — `saved → applied → oa (online assessment) → interview → offer / rejected`, with a status filter on the list
- **Dashboard stats** — counts by status, total count, and upcoming deadlines in the next 30 days
- **Ask your applications (RAG)** — `POST /rag/query` answers questions over your own applications ("which roles mention machine learning?") with grounded, cited chunks retrieved by a TF-IDF index; evaluated with a measured hit-rate / MRR harness (see below)
- **Two database modes** — SQLite by default for zero-setup local dev, PostgreSQL via `DATABASE_URL` (wired up in Docker Compose)

## Tech Stack

| Layer    | Tech |
|----------|------|
| Backend  | Python, FastAPI, SQLAlchemy 2.0, Pydantic, PyJWT, pytest |
| Frontend | React 18, TypeScript, Vite |
| Database | SQLite (local) / PostgreSQL 16 (Docker) |
| DevOps   | Docker Compose |

## Architecture

```
internship-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py       # FastAPI app: auth, applications, stats, and RAG routes
│   │   ├── models.py     # SQLAlchemy models (User, Application, status enum)
│   │   ├── schemas.py    # Pydantic request/response schemas
│   │   ├── security.py   # PBKDF2 password hashing + JWT issue/verify
│   │   ├── database.py   # Engine/session; DATABASE_URL selects SQLite or Postgres
│   │   └── rag/          # Retrieval feature: chunking, TF-IDF index, query service, evaluation
│   ├── eval/             # Retrieval eval set (sample corpus) + measured results
│   ├── tests/            # pytest suite (auth, CRUD, ownership, stats, RAG)
│   └── seed.py           # Optional demo data (clearly labeled examples)
├── frontend/
│   └── src/
│       ├── App.tsx       # Auth page + dashboard (stats, form, list)
│       ├── api.ts        # Typed API client
│       └── styles.css
└── docker-compose.yml    # Postgres + backend + frontend
```

The frontend talks to the backend over a small REST API. In dev, Vite proxies `/api` to `http://localhost:8000`, so no CORS configuration is needed beyond the backend defaults.

## Local Setup

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload   # http://localhost:8000, docs at /docs
```

Optional demo data (example companies only — not real applications):

```bash
python seed.py   # creates demo@example.com / demo-password-123
```

Run the tests:

```bash
pytest -q
```

### Frontend

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

### Docker Compose (full stack with PostgreSQL)

```bash
docker compose up --build
# Frontend: http://localhost:5173   Backend: http://localhost:8000/docs
```

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET    | `/health` | No | Health check |
| POST   | `/auth/register` | No | Create an account |
| POST   | `/auth/login` | No | Log in (OAuth2 form), returns a JWT |
| GET    | `/auth/me` | Yes | Current user |
| POST   | `/applications` | Yes | Create an application |
| GET    | `/applications?status=applied` | Yes | List my applications, optional status filter |
| GET    | `/applications/{id}` | Yes | Get one application |
| PUT    | `/applications/{id}` | Yes | Update an application |
| DELETE | `/applications/{id}` | Yes | Delete an application |
| GET    | `/stats` | Yes | Counts by status + upcoming deadlines (30 days) |
| POST   | `/rag/query` | Yes | Ask a question over my applications; returns cited retrieved chunks |

## Ask your applications (RAG)

`POST /rag/query` lets a signed-in user ask questions over **their own**
applications — e.g. "which of my applications mention PyTorch?" or "what is
the status of my frontend applications?".

How it works:

1. Each application becomes one document combining its structured fields
   (company, role, status, deadline, resume version) with its free-text notes.
2. Documents are split into overlapping chunks and indexed with TF-IDF
   weights (pure Python, in `backend/app/rag/` — no external APIs or keys).
3. The query is scored by cosine similarity; the answer is **extractive** —
   the top chunks themselves, each cited with its application id and score —
   so every result traces back to a real application. Queries with no chunk
   above the relevance threshold return `found: false` instead of a
   weak match dressed up as an answer.
4. The index is built per request from the requesting user's applications
   only, and a test verifies one user's data can never surface in another
   user's results.

### Evaluation

Retrieval quality is measured, not assumed. `backend/eval/eval_set.json`
holds a sample corpus of 12 short internship postings (written for this
evaluation) and 20 questions with a known correct document. Reproduce with:

```bash
cd backend
python -m app.rag.evaluate   # writes eval/results.json and eval/results.md
```

Measured results from the current code:

| Metric | Value |
|---|---|
| Documents / chunks | 12 / 12 |
| Questions | 20 |
| Hit rate @1 | 1.0 |
| Hit rate @3 | 1.0 |
| MRR | 1.0 |
| Mean query latency | 0.057 ms |

The perfect score reflects the eval set's size and its distinctive
vocabulary — it shows the pipeline is correct end to end, not that retrieval
is solved. A larger, messier eval set is the obvious next step. The pytest
suite also guards the bar: the shipped eval set must keep hit rate @3 ≥ 0.9
and MRR ≥ 0.8 or the build fails.
