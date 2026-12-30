# Digital Democracy — Civic Participation MVP

This branch adds a civic-participation portal to the existing Digital Democracy prototype while preserving the original Studio, Canvas, Logic Editor, Inspector, and Settings pages.

## What changed

- Added `civic.html`: responsive proposal feed, search/category/status filters, registration/login, proposal submission, voting, result breakdown, and comments.
- Added a FastAPI service under `backend/` with SQLAlchemy models for users, proposals, votes, and comments.
- Added PostgreSQL-backed local deployment using Docker Compose; SQLite remains the default for lightweight development/tests.
- Added a Civic Hub link to the existing `index.html` sidebar. The existing UI is not replaced.
- Added a GitHub Actions backend test workflow.
- Added [Civic Decision Workflow — Governance Specification](docs/civic-governance-workflow.md), translating the supplied process diagram into lifecycle gates, routing, audit requirements, acceptance criteria, and phased implementation work. This is a target specification, not a claim that all workflow stages are implemented.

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

The GitHub Pages site is static. It cannot host the Python API or a persistent database. Deploy the API and PostgreSQL separately, then open Civic Hub → API service URL and save the public HTTPS API base URL. The API URL is stored in the browser's local storage.

## Run locally

1. Copy `backend/.env.example` to `backend/.env` if using a direct Python run.
2. For a full local stack, set strong environment variables and run:

```bash
export POSTGRES_PASSWORD='use-a-long-local-password'
export JWT_SECRET='use-a-long-random-secret'
docker compose up --build
```

3. API health: `http://localhost:8000/health`
4. API documentation: `http://localhost:8000/docs`
5. Serve the static frontend locally (for example, `python -m http.server 5173` from the repository root), then open `http://localhost:5173` and select Civic Hub.

For a SQLite-only backend:

```bash
cd backend
python -m venv .venv
# activate the virtual environment
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register citizen |
| POST | `/api/auth/login` | Authenticate |
| GET | `/api/auth/me` | Current account |
| GET | `/api/proposals` | List/filter proposals |
| POST | `/api/proposals` | Create proposal (authenticated) |
| GET | `/api/proposals/{id}` | Proposal details |
| POST | `/api/proposals/{id}/votes` | Cast/update one consultation response |
| GET | `/api/proposals/{id}/results` | Aggregated counts and percentages |
| GET/POST | `/api/proposals/{id}/comments` | Discussion |
| PATCH | `/api/admin/proposals/{id}/status` | Admin moderation/status update |

## Roles and data integrity

- New registrations receive the `citizen` role. The application never accepts a role from the public registration payload.
- Only an administrator can change proposal status. Promote an account manually through a protected database administration process; never expose a public role-edit endpoint.
- A database unique constraint permits one vote record per account and proposal. The authenticated user can change their response while the proposal is open.
- Closed/under-review/implemented proposals reject new votes.
- Passwords are hashed with Argon2; API tokens are short-lived JWT bearer tokens.

## Governance workflow status

The current MVP supports proposal intake, basic account authentication, consultation responses, aggregate results, discussion, and admin status changes. The diagram's additional scope/measurability gates, integrity review and appeals, evidence register, consensus routing, deliberation, minority reports, execution monitoring, and public audit are specified as future work in the governance document. Implement these incrementally with database migrations and tests before presenting them as live features.

## Production checklist — required before public launch

- Deploy API behind HTTPS and configure exact CORS origins (no wildcard).
- Set a cryptographically random JWT secret and strong database credentials using the host's secret manager.
- Add Alembic migrations, database backups, rate limiting, email verification, password reset, moderation/reporting, and immutable security/audit events.
- Review privacy notice, data retention, consent, accessibility, and local legal obligations.
- Conduct independent application-security and threat-model reviews.
- Do not describe this advisory consultation feature as a secure national election or legally binding e-voting system. It does not implement ballot secrecy, voter-roll eligibility assurance, coercion resistance, end-to-end verifiability, or independent election certification.

## Prompt asset metadata

- Prompt ID: `DD-CIVIC-PLATFORM`
- Version: `1.2`
- Change: preserve existing design, add a civic portal, and document the diagram-driven governance lifecycle as a phased implementation target.
- QC: automated API tests run in GitHub Actions; browser/API integration must be tested against a deployed API before production.
