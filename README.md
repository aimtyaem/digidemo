# Digital Democracy — Civic Participation MVP

This branch adds a civic-participation portal to the existing Digital Democracy prototype while preserving the original Studio, Canvas, Logic Editor, Inspector, and Settings pages.

## What changed

- Added `civic.html`: responsive proposal feed, search/category/status filters, registration/login, proposal submission, voting, result breakdown, and comments.
- Added a FastAPI service under `backend/` with SQLAlchemy models for users, proposals, votes, comments, workflow events, and evidence records.
- Added PostgreSQL-backed local deployment using Docker Compose; SQLite remains the default for lightweight development/tests.
- Added a Civic Hub link to the existing `index.html` sidebar.
- Added GitHub Actions backend tests.
- Added the diagram-driven [Civic Decision Workflow specification](docs/civic-governance-workflow.md).
- Implemented Phase A foundations: lifecycle stage/version fields, append-only workflow transition events, evidence records, validated transition routes, admin authorization, and automated tests.

## Architecture

```
Existing GitHub Pages UI (index.html + civic.html)
                 |
                 | HTTPS JSON API + Bearer JWT
                 v
             FastAPI
                 |
             SQLAlchemy
                 |
        PostgreSQL (Docker)
```

GitHub Pages is static and cannot host the Python API or persistent database. Deploy the API and PostgreSQL separately, then configure the public HTTPS API base URL in Civic Hub.

## Run locally

1. Copy `backend/.env.example` to `backend/.env` if using a direct Python run.
2. For a full local stack, set strong environment variables and run:

```bash
export POSTGRES_PASSWORD='use-a-long-local-password'
export JWT_SECRET='use-a-long-random-secret'
docker compose up --build
```

3. API health: `http://localhost:8000/health`; API docs: `http://localhost:8000/docs`.
4. Serve the static frontend locally (for example, `python -m http.server 5173`) and open `http://localhost:5173`.

For SQLite-only development: install `backend/requirements.txt` and run `uvicorn app.main:app --reload` from `backend/`.

## Phase A workflow API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/proposals/{id}/workflow` | Public | Read append-only lifecycle history |
| POST | `/api/admin/proposals/{id}/workflow/transitions` | Admin | Request a validated stage transition with reason |
| GET | `/api/proposals/{id}/evidence` | Public | List evidence metadata and claims |
| POST | `/api/proposals/{id}/evidence` | Authenticated | Submit a source, claim, and limitations |

A proposal starts at `intake`, version 1, with an initial event. Admin transitions must follow the explicit directed transition map and include a reason. Each successful transition increments the version and records actor, from/to stages, reason, and timestamp. Invalid transitions return 409; non-admin transition attempts return 403. Evidence submissions are attributed to the authenticated submitter and are blocked for archived cases.

The startup compatibility check adds `workflow_stage` and `workflow_version` columns to an existing `proposals` table when absent. New workflow/evidence tables are created through SQLAlchemy metadata. For larger production schema evolution, move this compatibility step into versioned Alembic migrations before deployment.

## Existing API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register citizen |
| POST | `/api/auth/login` | Authenticate |
| GET | `/api/auth/me` | Current account |
| GET | `/api/proposals` | List/filter proposals |
| POST | `/api/proposals` | Create proposal |
| GET | `/api/proposals/{id}` | Proposal details |
| POST | `/api/proposals/{id}/votes` | Cast/update consultation response |
| GET | `/api/proposals/{id}/results` | Aggregated counts and percentages |
| GET/POST | `/api/proposals/{id}/comments` | Discussion |
| PATCH | `/api/admin/proposals/{id}/status` | Admin moderation/status update |

## Roles, audit, and data integrity

- Public registration always creates a `citizen`; clients cannot self-assign roles.
- Workflow transitions and proposal status changes require the administrator role.
- Workflow history is append-only through the API; no update/delete endpoint is provided.
- Each evidence record stores submitter, source URL, publisher/date where available, claim, limitations, metadata, and creation time.
- A database unique constraint permits one vote record per account and proposal; users may update their response while voting is open.
- Passwords use Argon2 hashing and API tokens are short-lived JWT bearer tokens.

## Governance boundary

Phase A supplies lifecycle persistence and controlled transitions; it does not yet automate scope/measurability scoring, anti-Sybil decisions, evidence quality grading, consensus calculation, deliberation facilitation, minority reports, execution monitoring, or public audits. Those remain later phases. Consultation is advisory, not election-grade or legally binding voting.

## Production checklist

- Deploy behind HTTPS with exact CORS origins and strong secrets.
- Adopt versioned Alembic migrations, backups, rate limiting, email verification, password reset, retention controls, and monitoring.
- Review privacy, accessibility, moderation appeals, and local legal obligations.
- Conduct independent security and threat-model reviews.
- Do not describe this advisory consultation feature as a secure national election or legally binding e-voting system.

## Prompt asset metadata

- Prompt ID: `DD-CIVIC-PLATFORM`
- Version: `1.3`
- Change: Phase A workflow engine foundations and tests.
