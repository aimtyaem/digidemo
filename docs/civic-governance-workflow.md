# Civic Decision Workflow — Governance Specification

**Project:** Digital Democracy / Civic Hub  
**Workflow version:** 1.1  
**Status:** Phase A and Phase B backend foundations implemented; later governance stages remain planned.

This specification translates the supplied workflow diagram into an auditable process for community proposals. The application remains an advisory civic-participation system, not an election system.

## 1. End-to-end lifecycle

### Intake and scope
Accept proposals from Civic Hub and approved integrations. Assign stable case IDs and capture category, language, geography, source, timestamps, and duplicate links. Review scope, affected groups, requested action, decision owner, measurable objectives, baseline, indicators, time horizon, and verification method. Incomplete cases return for revision or are parked with a reason and reopening criteria.

### Integrity, anti-Sybil, and compliance
Check duplicate/coordinated submissions, suspicious activity, spam, conflicts of interest, privacy exposure, harmful content, and participation rules. Risk signals are not proof of misconduct. Flagged cases require human review and an appeal path; preserve reasons and reviewer history.

### Evidence quality and representation
Assess provenance, recency, relevance, methodology, uncertainty, geographic coverage, and representation of affected groups. Preserve supporting and conflicting evidence and disclose limitations.

### Q2 — consensus analysis
The Phase B API publishes support, opposition, abstention, total participation, decisive votes, quorum status, support/opposition ratios, leading position, consensus indicator, thresholds, formula, and limitations.

**Configured defaults:** minimum participants = 1; high threshold = 0.80; medium threshold = 0.50. Administrators can configure these per proposal.

**Formula:** consensus_indicator = max(support, oppose) / (support + oppose).

- Abstentions count toward the minimum-participant quorum.
- Abstentions are excluded from the support/opposition denominator.
- The leading position is reported separately, so a high indicator can mean strong support or strong opposition.
- If quorum is not met, the band is insufficient_quorum.
- If there are no decisive votes after quorum, the band is no_decisive_votes.
- Otherwise: high when indicator ≥ high threshold; medium when indicator ≥ medium threshold; low otherwise.

This is a descriptive consultation signal, not a measure of legitimacy, population representativeness, or a binding decision. The current MVP has no verified eligible-population denominator, so quorum is an absolute participant count rather than a percentage of eligible citizens.

### Q2.5 — structured deliberation and amendments
Authenticated participants can submit proposed amendments. Each submission receives a sequential amendment version and preserves the proposed title, description, change summary, proposer, status, and review record. An administrator can accept or reject it with a reason. Acceptance updates the proposal text and increments its content version; earlier amendment records remain available. A reviewed amendment cannot be reviewed again.

### Minority reports
Authenticated participants can submit a minority report with a position and rationale. Reports are retained separately from the majority indicator and listed for public consultation. This prevents a single aggregate score from erasing material dissent.

### Polarization routing and Q3/Q4
The diagram's conflict classification, outreach cycles, decision-readiness checks, execution monitoring, public audit, and continue/amend/scale/sunset loop remain later implementation work. Consensus and minority reports provide inputs, not automatic decisions.

## 2. Phase B API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| PATCH | /api/admin/proposals/{id}/deliberation-config | Admin | Configure minimum quorum and thresholds |
| GET | /api/proposals/{id}/consensus | Public | Return transparent consensus calculation |
| POST | /api/proposals/{id}/amendments | Authenticated | Submit a versioned amendment |
| GET | /api/proposals/{id}/amendments | Public | List amendment history |
| POST | /api/admin/proposals/{id}/amendments/{amendment_id}/review | Admin | Accept/reject amendment with reason |
| POST | /api/proposals/{id}/minority-reports | Authenticated | Submit a minority report |
| GET | /api/proposals/{id}/minority-reports | Public | List minority reports |

All proposal-specific routes first verify that the proposal exists. Admin-only configuration and review operations use the existing administrator dependency. Citizen registration cannot assign an administrator role.

## 3. Required case record

Retain workflow events, evidence provenance and limitations, consultation counts, quorum settings, consensus formula and results, amendment versions and review reasons, minority reports, and later decision/implementation records. Public transparency must not expose private participant identities or sensitive moderation evidence.

## 4. Implementation plan

- **Phase A — foundations:** lifecycle fields, workflow events, evidence records, controlled transitions, authorization, tests. Implemented.
- **Phase B — deliberation and decision support:** configurable quorum, transparent consensus, minority reports, versioned amendments, tests. Backend foundations implemented.
- **Phase C — execution and accountability:** conflict routing, outreach-cycle controls, action plans, owners, milestones, outcome indicators, public audits, and continue/amend/scale/sunset decisions.
- **Phase D — production safeguards:** versioned database migrations, authorization review, rate limiting, abuse monitoring, retention controls, backups, independent security/privacy review, accessibility, and multilingual testing.

## 5. Minimum acceptance criteria

- Consensus output exposes all counts, denominators, quorum, formula, thresholds, leading position, and limitations.
- Abstentions are handled consistently and documented.
- Threshold configuration is admin-only and validates high threshold greater than medium threshold.
- Amendment submissions are versioned and prior records remain inspectable.
- Only administrators can accept/reject amendments; decisions require reasons and cannot be repeated.
- Minority reports remain separately accessible and are not collapsed into the consensus score.
- Consultation remains advisory; no automatic or legally binding decision is inferred from the indicator.


## 6. Phase C — Execution and Accountability

Phase C adds human-governed records and protected APIs for the post-deliberation stages. These records support accountability; they do not grant the application authority to commit public funds or bind a municipality.

### Conflict classification and mediation
Administrators classify a case as value/identity, factual uncertainty, resource, process, representation, or other, with low/medium/high severity, a summary, and a mediation-required flag. A resolution is recorded with the resolving administrator and timestamp. Classification is a routing aid, not a finding of fault or misconduct.

### Targeted outreach — maximum two cycles
Each case can have at most two recorded outreach cycles. Each cycle records target group, method (survey, local forum, open data, interview, or assembly), objective, findings, limitations, responsible administrator, and timestamp. Cycle 2 does not automatically resolve a conflict; it is a final additional consultation cycle. The API rejects a third cycle.

### Decision records and responsible authorities
A formal decision can be recorded only at decision readiness. Each version records outcome (adopt, pilot, budget, no action, or park), rationale, responsible authority, authority basis, deciding administrator, and conditions. Creating the first decision advances the case to decision_recorded and appends a workflow event. The named authority and basis must be verified by the real-world institution; an application administrator cannot confer statutory authority.

### Implementation plans, budgets, owners, and milestones
An implementation plan must reference a decision for the same proposal with an adopt, pilot, or budget outcome. It records named owner and organization, objective, budget amount, ISO currency code, funding source, start/target dates, and status. Milestones record deliverables, due dates, status, completion notes, and the administrator making the update. Budget entries are planning records, not payment instructions or proof of appropriation.

### Outcome monitoring and public audits
Outcome metrics retain baseline, target, current value, unit, source, measurement date, and recorder. Public audit records retain auditor identity, scope, findings, recommendations, and evidence summary. Only records explicitly marked published are returned by the public audit endpoint. Publication remains an administrator action; sensitive personal information should not be placed in public audit fields.

### Continue / amend / scale / sunset
An administrator records a lifecycle review against a decision version, with one of continue, amend, scale, or sunset and a reason. When the case is at public_audit, continue/scale routes back to execution_monitoring, amend routes to scope_revision, and sunset archives the case. All resulting stage changes append workflow events. Lifecycle reviews remain explicit human decisions and are not calculated from consensus scores.

### Phase C API summary

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | /api/admin/proposals/{id}/conflicts | Admin | Classify a conflict |
| POST | /api/admin/proposals/{id}/conflicts/{conflict_id}/resolve | Admin | Record mediation resolution |
| GET | /api/proposals/{id}/conflicts | Public | List conflict records |
| POST | /api/admin/proposals/{id}/outreach-cycles | Admin | Record cycle 1 or 2 |
| GET | /api/proposals/{id}/outreach-cycles | Public | Read outreach history |
| POST | /api/admin/proposals/{id}/decisions | Admin | Record formal decision and authority |
| GET | /api/proposals/{id}/decisions | Public | Read decision versions |
| POST | /api/admin/proposals/{id}/implementation-plans | Admin | Create plan linked to an eligible decision |
| POST | /api/admin/implementation-plans/{plan_id}/milestones | Admin | Add milestone |
| PATCH | /api/admin/milestones/{milestone_id} | Admin | Update milestone status |
| GET | /api/proposals/{id}/milestones | Public | Read milestone status |
| POST | /api/admin/proposals/{id}/outcome-metrics | Admin | Record outcome observation |
| GET | /api/proposals/{id}/outcome-metrics | Public | Read outcome observations |
| POST | /api/admin/proposals/{id}/public-audits | Admin | Record audit |
| GET | /api/proposals/{id}/public-audits | Public | Read published audits |
| POST | /api/admin/proposals/{id}/lifecycle-reviews | Admin | Record lifecycle choice |
| GET | /api/proposals/{id}/lifecycle-reviews | Public | Read lifecycle history |

Phase C data tables are created by the existing SQLAlchemy metadata startup. Existing installations should still move to versioned Alembic migrations before production. Public endpoints intentionally omit unpublished audit reports, while other public records must be reviewed for personal or confidential information before deployment.
