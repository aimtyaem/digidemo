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


## Phase B — Deliberation and Decision Support

Phase B backend foundations are implemented. The proposal record stores configurable minimum-participant quorum and high/medium consensus thresholds. Administrators configure them per proposal; defaults are 1 participant, 0.80 high, and 0.50 medium.

The public consensus endpoint is GET /api/proposals/{id}/consensus. It returns support, oppose, abstain, total participants, decisive votes, quorum status, support/opposition ratios, leading position, indicator, thresholds, formula, abstention policy, and limitations. Formula: consensus_indicator = max(support, oppose) / (support + oppose). Abstentions count toward minimum-participant quorum but are excluded from the decisive-vote denominator. The leading position is separate, so high consensus can mean strong support or strong opposition. Without quorum the band is insufficient_quorum; with quorum but no decisive votes it is no_decisive_votes. Otherwise thresholds classify high, medium, or low. This is descriptive, not a legitimacy score or binding decision; quorum is an absolute participant count because no verified eligible-population denominator exists.

Authenticated participants can submit versioned amendments and minority reports. Amendment records preserve each submitted version and review history. Administrators accept/reject amendments with a reason; acceptance updates proposal content and increments content_version. Reviewed amendments cannot be reviewed twice. Minority reports remain separately available and do not alter the consensus calculation.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| PATCH | /api/admin/proposals/{id}/deliberation-config | Admin | Configure quorum and thresholds |
| GET | /api/proposals/{id}/consensus | Public | Transparent consensus result |
| POST | /api/proposals/{id}/amendments | Authenticated | Submit amendment version |
| GET | /api/proposals/{id}/amendments | Public | Read amendment history |
| POST | /api/admin/proposals/{id}/amendments/{amendment_id}/review | Admin | Accept/reject with reason |
| POST | /api/proposals/{id}/minority-reports | Authenticated | Submit minority report |
| GET | /api/proposals/{id}/minority-reports | Public | Read minority reports |

The startup compatibility check also adds Phase B proposal fields to existing databases. For production, replace startup ALTER compatibility logic with versioned Alembic migrations. The old governance-boundary section above should be read together with this Phase B addendum: consensus, amendments, and minority-report APIs now exist; conflict mediation, outreach-cycle controls, execution monitoring, and public audit remain future work.

- Prompt asset version: 1.4 — Phase B deliberation and decision-support backend.


## Phase C — Execution and Accountability

Phase C backend foundations are available on the feature branch. Admin-only endpoints support conflict classification and mediation resolution; targeted outreach is recorded in a maximum of two cycles per proposal; formal decisions capture outcome, rationale, responsible authority, authority basis, and conditions. Implementation plans link to an eligible decision and record owners, organization, budget/currency, funding source, and dates. Milestones track deliverables and status. Outcome metrics preserve baseline, target, current value, unit, source, and measurement date. Public audit records are visible through the public endpoint only when marked published. Lifecycle reviews record continue, amend, scale, or sunset; when performed at public_audit, the workflow routes continue/scale to execution_monitoring, amend to scope_revision, and sunset to archived.

All decision, implementation, metric, audit, and lifecycle write endpoints require an administrator. A decision can only be recorded at decision_readiness; implementation plans require an adopt, pilot, or budget decision. These records are governance workflow data, not proof of legal authority, appropriated funding, completed delivery, or independent audit. The named responsible authority and authority basis require real-world verification.

See [the Phase C governance specification](docs/civic-governance-workflow.md#6-phase-c--execution-and-accountability) for endpoint details and lifecycle rules.

- Prompt asset version: 1.5 — Phase C execution and accountability backend.


## Phase D — Production Readiness and Governance Assurance

Phase D adds production configuration validation, request/security headers, trusted-host support, production API-docs shutdown, database readiness, privacy export, append-only application-level admin audit logging with SHA-256 chain verification, Alembic migrations, Docker startup migrations, CI migration validation and container build, plus an English/Arabic language switch and initial accessibility improvements.

### Migrations and startup

The API no longer mutates the schema during import. Run migrations before starting the service:

```bash
cd backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The Docker image runs `alembic upgrade head` before Uvicorn. Existing MVP tables are preserved by the non-destructive baseline migration. Back up production databases before upgrades.

### Security and privacy endpoints

- `GET /ready` checks database connectivity; `/health` remains the liveness endpoint.
- `GET /api/auth/export` exports the authenticated user's profile, created proposals, votes, and comments.
- Mutating `/api/admin/*` requests append application-level audit records. `GET /api/admin/audit-integrity` verifies the hash chain and requires admin access.
- Production rejects weak/default JWT secrets, wildcard CORS, and SQLite. Set `ENVIRONMENT=production`, `JWT_SECRET` (unique, 32+ characters), `DATABASE_URL` for PostgreSQL, exact `CORS_ORIGINS`, and `TRUSTED_HOSTS`.

The hash chain is tamper-evident, not immutable against a database owner. For stronger assurance, forward logs to independently administered append-only/WORM storage and serialize concurrent writers. Rate limiting, bot controls, account verification/recovery, retention/deletion workflows, backups/restore drills, and independent penetration testing remain release requirements.

### Accessibility and language

Civic Hub includes an English/Arabic language selector and RTL layout, keyboard skip link, focus indicators, and accessible labels for key controls. This is an initial bilingual foundation, not complete Arabic localization or WCAG conformance. Proposal cards, dialogs, and validation messages still need localization and a full WCAG 2.2 AA audit.

See [Phase D Production Readiness and Governance Assurance](docs/phase-d-production-readiness.md).

- Prompt asset version: 1.6 — Phase D production-readiness foundations.
