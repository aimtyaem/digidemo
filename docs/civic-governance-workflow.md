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
