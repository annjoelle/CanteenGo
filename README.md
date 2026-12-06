# CanteenGo

Mobile-first web app for preordering food from USTP canteen stalls (CS111 Startup Simulation, Group 1).
Read `canteengo-prd.md` (PRD Draft 1.0) and `canteengo-decisions.md` for scope (add them under `docs/`); **the decisions doc wins where they differ**.

**Status: Milestone 1 (project foundation).** Sign-in with demo accounts and a read-only catalogue
(stalls, categories, cross-stall menu search) backed by PostgreSQL. Cart, checkout, order QR pickup and the
stall order queue are Milestone 2.

## Layout

```
compose.yaml   PostgreSQL 17 (service "db")
backend/       FastAPI, SQLAlchemy 2, Alembic, psycopg 3 (Python 3.13)
  app/auth/      sign-in and server-side sessions
  app/catalog/   stalls, categories, menu
  app/models.py  full schema from PRD §9 + order QR fields (decisions §3)
  app/seed_demo.py  idempotent demo seed
  alembic/       migrations
  tests/         pytest, runs against a separate canteengo_test database
frontend/      React + TypeScript + Vite + React Router + Redux Toolkit / RTK Query
```

## Requirements

- Docker (for PostgreSQL 17)
- Python 3.13
- Node.js 20.19+ or 22.12+ (Vite 8)

## First run

```bash
# 1. Repository root: config and database
cp .env.example .env            # then set your own DEMO_PASSWORD
docker compose up -d db

# 2. backend/
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
alembic upgrade head
python -m app.seed_demo          # safe to rerun; never duplicates records
uvicorn app.main:app --reload    # http://localhost:8000/api/docs

# 3. frontend/ (new terminal)
cd frontend
npm ci
npm run dev                      # http://localhost:5173
```

The backend reads `.env` from the repository root or `backend/`. Keep `.env` out of Git.

### Demo accounts

All are fictional and use the `DEMO_PASSWORD` from your `.env` (the seed resets them to it on each run).

| Email | Role |
|---|---|
| student@canteengo.test | Customer |
| student2@canteengo.test | Customer (for account-isolation checks later) |
| sweettooth@canteengo.test | Staff, Sweet Tooth |
| snackcorner@canteengo.test | Staff, Snack Corner |
| brewgo@canteengo.test | Staff, Brew & Go |

Customer self sign-up is still an open decision (decisions doc §6), so only these pre-created accounts exist for now.

### Check it works (Milestone 1 exit)

1. http://localhost:5173 lists Brew & Go, Snack Corner and Sweet Tooth.
2. **Menu** shows items from all three stalls; search "halo" or filter by Drinks.
3. **Log in** as `student@canteengo.test`, then **Orders** opens. Log in as a staff account to see its stall dashboard.

Stall status uses Asia/Manila time, so stalls show **Closed** outside their hours.

## API (under `/api/v1`)

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/login` | Sets an HttpOnly session cookie (`cg_session`) and a CSRF cookie (`cg_csrf`) |
| GET | `/auth/me` | 401 when signed out; staff get their assigned stalls |
| POST | `/auth/logout` | Needs header `X-CSRF-Token` matching `cg_csrf` |
| GET | `/stalls`, `/stalls/{id}` | Region, counter label, landmark, hours, open/closed/paused status; detail includes the menu |
| GET | `/categories` | |
| GET | `/menu?q=&category=&stall=` | `q` matches item or stall name; `category` is a slug; `stall` is an ID |
| GET | `/health` | Database check |

Errors use one envelope: `{"error": {"code", "message", "details"}}` (401 no session, 403 forbidden, 404, 409, 422 with field details).
OpenAPI docs: http://localhost:8000/api/docs.

## Tests

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest
```

Tests drop and recreate a `canteengo_test` database on the compose server, run the Alembic migrations and the seed,
then exercise sign-in and the catalogue. Set `TEST_DATABASE_URL` to use another server.

## Notes and open decisions

- **Order QR pickup** (replaces the PRD's ID photo/OCR): `orders` already has `pickup_token_hash` (unique) and
  `pickup_code` (unique among a stall's active orders). No campus ID number is stored anywhere.
- **Pickup policy** is not final. The seed makes 15-minute slots with capacity 10 within each stall's hours for
  today and tomorrow (`SLOT_INTERVAL_MINUTES`, `SLOT_CAPACITY`, `--days`).
- Stall layout, hours and menus are **labelled sample data**, not real merchants. Counter photos are not added yet.
- Passwords are hashed with scrypt; only SHA-256 hashes of session and CSRF tokens are stored.
  Set `COOKIE_SECURE=true` behind HTTPS.
