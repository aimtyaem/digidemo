# Civic Decision Workflow — Governance Specification

**Project:** Digital Democracy / Civic Hub  
**Workflow version:** 1.0  
**Status:** Proposed governance workflow; not yet implemented as an automated state machine.

This specification translates the supplied workflow diagram into an auditable process for community proposals. It extends the current advisory consultation MVP without representing it as an election system or claiming that the workflow is already enforced by the application.

## 1. End-to-end lifecycle

### Intake — issue submission
Accept submissions from Civic Hub, the studio feed, or approved RSS/API integrations. Create a case record with a stable case ID, category, language, geographic scope, source, timestamps, and duplicate-detection links.

**Q0A — complete scope?** Check that the problem, affected area, beneficiaries, requested action, and decision owner are clear. If not, return for scope revision and preliminary consultation. Limit this loop to two iterations; after that, archive/park with a reason and reopening criteria.

**Q0B — civic measurability rubric?** Confirm measurable objectives, baseline, indicators, time horizon, and verification method. If these are missing, return for clarification or park the case with the limitation documented.

### Q0.5 — integrity, anti-Sybil, and compliance gate
Check duplicate/coordinated submissions, suspicious account activity, spam, conflicts of interest, privacy exposure, harmful content, and applicable participation rules. Automated risk scores are signals, not proof of misconduct. Verified cases proceed; flagged cases enter an audit/quarantine queue with a human appeal path; rejected cases retain a reason, reviewer, timestamp, and reopening route. A flag is not a final rejection.

### Q1 — evidence quality and representation
Assess provenance, recency, relevance, methodology, uncertainty, geographic coverage, and representation of affected groups. Record supporting and conflicting evidence. If evidence is insufficient, proceed only with a documented limitation or park the case; never convert missing evidence into a positive finding.

### Q2 — consensus analysis
Summarize support, opposition, abstention, participation/quorum, stakeholder representation, evidence strength, and confidence/uncertainty where data supports it. The diagram specifies three routing bands:
- High consensus: r ≥ 0.80 and quorum met → Q3 decision-readiness checks and minority report.
- Intermediate consensus: 0.50 ≤ r < 0.80 → Q2.5 structured deliberation and versioned amendments.
- Low consensus or high dissent: r < 0.50 or high dissent → polarization routing and conflict-type assessment.

Here, r is a configurable consensus indicator that the project must define and validate. Publish its formula, denominator, quorum rule, and limitations before using it. It is not a universal measure of legitimacy, and minority views must not be hidden behind one score.

### Q2.5 — structured deliberation
For intermediate consensus, open a time-bounded deliberation round. Publish amendments as versioned changes, preserve earlier versions, record reasons, and allow comparison with the original proposal. Re-run evidence and consensus checks after material amendments.

### Polarization routing
Classify the disagreement before selecting an intervention. Value/identity conflicts route to a citizen assembly, facilitated mediation, or inclusive forum. Factual uncertainty routes to targeted outreach, surveys, local forums, and open data. Limit targeted outreach to two cycles; record participation gaps and do not treat non-response as agreement.

### Q3 — decision readiness
Check that scope and measurable objectives are complete; evidence and limitations are disclosed; quorum and consensus calculations are reproducible; minority reports and material objections are attached; integrity flags/conflicts are resolved or disclosed; and the proposed action is within the responsible body's authority. Decision branches: adopt, pilot, budget, or no action. Record the decision-maker, rationale, conditions, and review date. Consultation remains advisory unless a separate lawful process makes it binding.

### Q4 — execution and outcome monitoring
For adopted or piloted actions, publish an implementation plan with owner, milestones, budget where applicable, baseline, outcome indicators, targets, and reporting cadence. Track delivery and outcomes separately: completed activity is not proof of impact. Conduct a public audit and impact review, then choose continue/scale, amend scope, or sunset. Recommendations and minority reports feed the public record and next review cycle.

## 2. Required case record

Retain an append-only event history containing case ID, stage, status, version, timestamps, source, category, language, geographic scope, duplicate links, gate results, integrity flags and appeals, evidence provenance and limitations, consultation rules and counts, quorum and consensus formula, amendments/version diffs, deliberation/outreach activities, decision branch and rationale, minority report, responsible owner, implementation milestones, audit findings, and final continue/amend/scale/sunset outcome.

Use pseudonymous public identifiers where possible. Restrict personal data and sensitive moderation evidence; transparency does not require exposing participant identities or private reports.

## 3. Suggested application stages

The MVP's existing statuses (open, under_review, closed, implemented) are too coarse for this workflow. Preserve them for compatibility while introducing a separate workflow-stage field and controlled transition service.

Suggested stages: intake; scope_review; measurability_review; integrity_review; evidence_review; consensus_analysis; structured_deliberation; polarization_routing; decision_readiness; decision_recorded; execution_monitoring; public_audit; scope_revision; archived.

A transition requires an authorized actor, valid prior stage, reason, and required checklist/evidence. Rejected, quarantined, parked, and sunset outcomes should be recorded with reasons rather than destructive deletion.

## 4. Implementation plan

**Phase A — foundations:** workflow stage/version fields; append-only workflow event table; evidence and amendment records; server-side transition validation and role permissions; tests for valid/invalid transitions.

**Phase B — deliberation and decision support:** configurable quorum and consensus rules; publish formula and inputs; minority reports; deliberation rounds and amendment history; conflict routing and outreach-cycle limits.

**Phase C — execution and accountability:** action plans, owners, milestones, outcome indicators, public audit summaries, continue/amend/scale/sunset decisions, privacy-aware timelines and audit exports.

**Phase D — production safeguards:** database migrations; authorization review; rate limiting and abuse monitoring; retention controls and backups; independent security/privacy review; accessibility and multilingual intake testing; explicit separation from election-grade or legally binding voting.

## 5. Minimum acceptance criteria

- Every case receives a stable ID and traceable current stage.
- Scope and measurability gates cannot be bypassed without an authorized, reasoned override.
- Integrity flags enter a reviewable quarantine/appeal path; a flag alone does not establish wrongdoing.
- Evidence preserves provenance, limitations, and conflicting findings.
- Consensus outputs expose inputs, quorum, formula, uncertainty, and minority positions.
- Amendments are versioned and prior versions remain inspectable.
- Deliberation/outreach limits are enforced and visible.
- Decision records identify branch, rationale, responsible actor, and conditions.
- Monitoring distinguishes outputs from outcomes and feeds a public audit.
- Continue, amend, scale, sunset, and archive outcomes preserve reasons and reopening criteria.
- Public views do not expose private participant or moderation data.

## 6. Current implementation boundary

The current Civic Hub provides registration/login, proposal submission, support/oppose/abstain responses, aggregate results, comments, and admin status changes. This document is the target process specification. The additional gates, evidence register, consensus routing, deliberation, appeals, execution monitoring, and audit trail require implementation and tests before they can be described as active platform capabilities.
