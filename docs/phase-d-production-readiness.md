# Phase D — Production Readiness and Governance Assurance

## Security configuration
- Production startup rejects a development/default JWT secret, secrets shorter than 32 characters, wildcard CORS, and SQLite.
- JWT lifetime defaults to 30 minutes. Use a secret manager and rotate secrets with a planned token invalidation window.
- Production disables interactive OpenAPI documentation and enables trusted-host validation when configured.
- Responses include request IDs and security headers. HTTPS/HSTS is expected at the production ingress.
- The API does not implement an election-grade identity proofing or Sybil-resistance system. Add rate limits, bot controls, email verification, password reset, and monitoring at a trusted gateway before public launch.

## Privacy
- Authenticated users can request a JSON export of their account profile, proposals they created, votes, and comments at GET /api/auth/export.
- Do not put sensitive personal data in public comments, evidence metadata, or public audit fields.
- Establish a lawful retention schedule, deletion/correction workflow, incident response, processor agreements, and a privacy notice before launch. This MVP does not claim legal compliance or provide self-service erasure of records that are referenced by public governance history.

## Versioned migrations
- Alembic configuration and an initial compatibility migration are in backend/migrations.
- The migration creates missing Phase A–D tables and adds workflow/deliberation columns to existing proposal tables without dropping existing data.
- Startup no longer performs schema mutation. Apply `alembic upgrade head` before starting the API.
- The baseline migration has a deliberately non-destructive downgrade. Take a verified backup before production upgrades; future changes must use new forward migrations.

## Audit integrity
- Mutating requests to /api/admin/* append a SecurityAuditLog record containing request ID, actor (when authenticated), method, path, status, timestamp, previous hash, and current hash.
- The chain is SHA-256(previous hash + canonical JSON record). GET /api/admin/audit-integrity verifies continuity and hashes; administrator access required.
- ORM update/delete operations are rejected for audit rows. This is tamper-evident application-level logging, not WORM storage: a database owner can still alter tables. Export logs to an independently administered append-only store and protect backups for stronger assurance.
- Concurrent writers require serialization at the database/ingress layer for strict global hash-chain ordering. Treat the built-in chain as a prototype assurance layer until that is deployed.

## Accessibility and multilingual support
- Civic Hub adds a keyboard-visible skip link, explicit focus indicators, accessible labels on key controls, and an English/Arabic language switch with RTL layout.
- The current language switch translates the main hero, proposal section heading, and account-panel controls. Proposal cards, validation messages, and all dialog content are not yet fully localized; do not describe the interface as fully bilingual.
- Continue with WCAG 2.2 AA review: semantic labels, screen-reader announcements, contrast, keyboard dialog focus/return, reduced motion, zoom/reflow, and Arabic content QA with native speakers.

## Deployment reliability
- The container now installs dependencies, runs Alembic migrations, then starts Uvicorn.
- Docker Compose requires explicit production database password, JWT secret, CORS origins, and trusted hostnames; the API restarts unless stopped.
- /health is a process health check; /ready verifies database connectivity. Configure the platform load balancer to use readiness for traffic routing and health for liveness.
- CI compiles app and migration modules, upgrades a clean SQLite CI database, runs API tests, and builds the Docker image.
- Production operations still require PostgreSQL backups and restore drills, TLS termination, managed secrets, monitoring/alerts, resource limits, and a staged migration rollout.

## Phase D API additions
| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | /ready | Public | Database readiness probe |
| GET | /api/auth/export | Authenticated | Export caller-owned account data |
| GET | /api/admin/audit-integrity | Admin | Verify audit hash chain |

## Release boundary
Phase D improves operational foundations but is not a security certification, accessibility conformance claim, legal compliance determination, or election-grade system. A production launch should follow independent penetration testing, privacy/legal review, accessibility audit, disaster-recovery test, and a controlled pilot.
