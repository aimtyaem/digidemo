from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func
from .database import get_db
from .models import User, Proposal, Vote, Comment, WorkflowEvent, EvidenceRecord, Amendment, MinorityReport, ConflictAssessment, OutreachCycle, DecisionRecord, ImplementationPlan, ImplementationMilestone, OutcomeMetric, PublicAudit, LifecycleReview, SecurityAuditLog
from .schemas import UserCreate, LoginIn, TokenOut, UserOut, ProposalCreate, ProposalOut, VoteCreate, VoteOut, ResultsOut, CommentCreate, CommentOut, ProposalStatusUpdate, WorkflowTransitionIn, WorkflowEventOut, EvidenceCreate, EvidenceOut, DeliberationConfigIn, ConsensusOut, AmendmentCreate, AmendmentReviewIn, AmendmentOut, MinorityReportCreate, MinorityReportOut, ConflictAssessmentCreate, ConflictResolutionIn, ConflictAssessmentOut, OutreachCycleCreate, OutreachCycleOut, DecisionRecordCreate, DecisionRecordOut, ImplementationPlanCreate, ImplementationPlanOut, MilestoneCreate, MilestoneUpdate, MilestoneOut, OutcomeMetricCreate, OutcomeMetricOut, PublicAuditCreate, PublicAuditOut, LifecycleReviewCreate, LifecycleReviewOut
from .security import hash_password, verify_password, create_access_token
from .deps import get_current_user, require_admin

router = APIRouter(prefix="/api")

WORKFLOW_STAGES = {
    "intake", "scope_review", "measurability_review", "integrity_review",
    "evidence_review", "consensus_analysis", "structured_deliberation",
    "polarization_routing", "decision_readiness", "decision_recorded",
    "execution_monitoring", "public_audit", "scope_revision", "archived",
}
WORKFLOW_TRANSITIONS = {
    "intake": {"scope_review", "archived"},
    "scope_review": {"measurability_review", "scope_revision", "archived"},
    "measurability_review": {"integrity_review", "scope_revision", "archived"},
    "integrity_review": {"evidence_review", "scope_revision", "archived"},
    "evidence_review": {"consensus_analysis", "scope_revision", "archived"},
    "consensus_analysis": {"decision_readiness", "structured_deliberation", "polarization_routing", "scope_revision", "archived"},
    "structured_deliberation": {"evidence_review", "consensus_analysis", "polarization_routing", "scope_revision", "archived"},
    "polarization_routing": {"structured_deliberation", "evidence_review", "consensus_analysis", "scope_revision", "archived"},
    "decision_readiness": {"decision_recorded", "evidence_review", "scope_revision", "archived"},
    "decision_recorded": {"execution_monitoring", "public_audit", "archived"},
    "execution_monitoring": {"public_audit", "scope_revision", "archived"},
    "public_audit": {"execution_monitoring", "scope_revision", "archived"},
    "scope_revision": {"scope_review", "archived"},
    "archived": set(),
}

def _proposal_or_404(db: Session, proposal_id: int) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    return proposal

def _consensus(proposal: Proposal, counts: dict) -> dict:
    support, oppose, abstain = (counts.get(k, 0) for k in ("support", "oppose", "abstain"))
    total = support + oppose + abstain
    decisive = support + oppose
    support_ratio = support / decisive if decisive else 0.0
    oppose_ratio = oppose / decisive if decisive else 0.0
    indicator = max(support, oppose) / decisive if decisive else 0.0
    leading = "support" if support > oppose else "oppose" if oppose > support else "tie"
    quorum_met = total >= proposal.quorum_minimum
    if not quorum_met:
        band = "insufficient_quorum"
    elif decisive == 0:
        band = "no_decisive_votes"
    elif indicator >= proposal.consensus_high_threshold:
        band = "high"
    elif indicator >= proposal.consensus_medium_threshold:
        band = "medium"
    else:
        band = "low"
    return {
        "proposal_id": proposal.id, "total_participants": total, "support": support,
        "oppose": oppose, "abstain": abstain, "decisive_votes": decisive,
        "quorum_minimum": proposal.quorum_minimum, "quorum_met": quorum_met,
        "support_ratio": round(support_ratio, 4), "oppose_ratio": round(oppose_ratio, 4),
        "consensus_indicator": round(indicator, 4), "leading_position": leading, "band": band,
        "high_threshold": proposal.consensus_high_threshold,
        "medium_threshold": proposal.consensus_medium_threshold,
        "formula": "consensus_indicator = max(support, oppose) / (support + oppose); ratios use decisive votes only.",
        "abstention_policy": "Abstentions count toward the minimum-participant quorum but are excluded from the support/oppose consensus denominator.",
        "limitation": "This is a descriptive consultation signal, not a measure of legitimacy or a binding decision. It does not establish the eligible population or representativeness.",
    }

@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email is already registered")
    user = User(name=payload.name.strip(), email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": create_access_token(str(user.id)), "user": user}

@router.post("/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": create_access_token(str(user.id)), "user": user}

@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user

@router.get("/proposals", response_model=list[ProposalOut])
def list_proposals(q: str | None = None, category: str | None = None, status: str | None = None,
                   limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                   db: Session = Depends(get_db)):
    stmt = select(Proposal).order_by(Proposal.created_at.desc()).limit(limit).offset(offset)
    if q:
        term = f"%{q}%"
        stmt = stmt.where(Proposal.title.ilike(term) | Proposal.description.ilike(term))
    if category:
        stmt = stmt.where(Proposal.category == category)
    if status:
        stmt = stmt.where(Proposal.status == status)
    return db.scalars(stmt).all()

@router.post("/proposals", response_model=ProposalOut, status_code=201)
def create_proposal(payload: ProposalCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposal = Proposal(title=payload.title.strip(), description=payload.description.strip(),
                        category=payload.category.strip(), created_by=user.id,
                        workflow_stage="intake", workflow_version=1, content_version=1,
                        quorum_minimum=1, consensus_high_threshold=0.8, consensus_medium_threshold=0.5)
    db.add(proposal)
    db.flush()
    db.add(WorkflowEvent(proposal_id=proposal.id, from_stage=None, to_stage="intake",
                         actor_id=user.id, reason="Proposal submitted", version=1))
    db.commit()
    db.refresh(proposal)
    return proposal

@router.get("/proposals/{proposal_id}", response_model=ProposalOut)
def get_proposal(proposal_id: int, db: Session = Depends(get_db)):
    return _proposal_or_404(db, proposal_id)

@router.get("/proposals/{proposal_id}/workflow", response_model=list[WorkflowEventOut])
def workflow_history(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(WorkflowEvent).where(WorkflowEvent.proposal_id == proposal_id).order_by(WorkflowEvent.id)).all()

@router.post("/admin/proposals/{proposal_id}/workflow/transitions", response_model=WorkflowEventOut, status_code=201)
def transition_workflow(proposal_id: int, payload: WorkflowTransitionIn,
                        db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    if payload.to_stage not in WORKFLOW_STAGES:
        raise HTTPException(422, "Unknown workflow stage")
    if payload.to_stage not in WORKFLOW_TRANSITIONS.get(proposal.workflow_stage, set()):
        raise HTTPException(409, f"Transition from {proposal.workflow_stage} to {payload.to_stage} is not allowed")
    old_stage = proposal.workflow_stage
    proposal.workflow_stage = payload.to_stage
    proposal.workflow_version += 1
    event = WorkflowEvent(proposal_id=proposal.id, from_stage=old_stage, to_stage=payload.to_stage,
                          actor_id=admin.id, reason=payload.reason.strip(), version=proposal.workflow_version)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event

@router.get("/proposals/{proposal_id}/evidence", response_model=list[EvidenceOut])
def list_evidence(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(EvidenceRecord).where(EvidenceRecord.proposal_id == proposal_id).order_by(EvidenceRecord.id)).all()

@router.post("/proposals/{proposal_id}/evidence", response_model=EvidenceOut, status_code=201)
def add_evidence(proposal_id: int, payload: EvidenceCreate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    proposal = _proposal_or_404(db, proposal_id)
    if proposal.workflow_stage == "archived":
        raise HTTPException(409, "Cannot add evidence to an archived case")
    record = EvidenceRecord(proposal_id=proposal_id, submitted_by=user.id, title=payload.title.strip(),
        source_url=str(payload.source_url) if payload.source_url else None, publisher=payload.publisher,
        published_at=payload.published_at, claim=payload.claim.strip(), limitations=payload.limitations,
        metadata_json=payload.metadata)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

@router.patch("/admin/proposals/{proposal_id}/deliberation-config", response_model=ProposalOut)
def update_deliberation_config(proposal_id: int, payload: DeliberationConfigIn,
                               db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    proposal.quorum_minimum = payload.quorum_minimum
    proposal.consensus_high_threshold = payload.consensus_high_threshold
    proposal.consensus_medium_threshold = payload.consensus_medium_threshold
    db.commit()
    db.refresh(proposal)
    return proposal

@router.get("/proposals/{proposal_id}/consensus", response_model=ConsensusOut)
def consensus_summary(proposal_id: int, db: Session = Depends(get_db)):
    proposal = _proposal_or_404(db, proposal_id)
    rows = db.execute(select(Vote.choice, func.count(Vote.id)).where(Vote.proposal_id == proposal_id).group_by(Vote.choice)).all()
    return _consensus(proposal, dict(rows))

@router.post("/proposals/{proposal_id}/amendments", response_model=AmendmentOut, status_code=201)
def propose_amendment(proposal_id: int, payload: AmendmentCreate, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    proposal = _proposal_or_404(db, proposal_id)
    if proposal.workflow_stage == "archived":
        raise HTTPException(409, "Cannot amend an archived case")
    latest = db.scalar(select(func.max(Amendment.version)).where(Amendment.proposal_id == proposal_id)) or 0
    amendment = Amendment(proposal_id=proposal_id, proposed_by=user.id, version=latest + 1,
                          title=payload.title.strip(), description=payload.description.strip(),
                          change_summary=payload.change_summary.strip(), status="proposed")
    db.add(amendment)
    db.commit()
    db.refresh(amendment)
    return amendment

@router.get("/proposals/{proposal_id}/amendments", response_model=list[AmendmentOut])
def list_amendments(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(Amendment).where(Amendment.proposal_id == proposal_id).order_by(Amendment.version)).all()

@router.post("/admin/proposals/{proposal_id}/amendments/{amendment_id}/review", response_model=AmendmentOut)
def review_amendment(proposal_id: int, amendment_id: int, payload: AmendmentReviewIn,
                     db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    amendment = db.scalar(select(Amendment).where(Amendment.id == amendment_id, Amendment.proposal_id == proposal_id))
    if not amendment:
        raise HTTPException(404, "Amendment not found")
    if amendment.status != "proposed":
        raise HTTPException(409, "Amendment has already been reviewed")
    if payload.decision == "accepted":
        proposal.title = amendment.title
        proposal.description = amendment.description
        proposal.content_version += 1
    amendment.status = payload.decision
    amendment.reviewed_by = admin.id
    amendment.review_reason = payload.reason.strip()
    amendment.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(amendment)
    return amendment

@router.post("/proposals/{proposal_id}/minority-reports", response_model=MinorityReportOut, status_code=201)
def submit_minority_report(proposal_id: int, payload: MinorityReportCreate, db: Session = Depends(get_db),
                           user: User = Depends(get_current_user)):
    proposal = _proposal_or_404(db, proposal_id)
    if proposal.workflow_stage == "archived":
        raise HTTPException(409, "Cannot submit a report to an archived case")
    report = MinorityReport(proposal_id=proposal_id, submitted_by=user.id,
                            position=payload.position, rationale=payload.rationale.strip())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report

@router.get("/proposals/{proposal_id}/minority-reports", response_model=list[MinorityReportOut])
def list_minority_reports(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(MinorityReport).where(MinorityReport.proposal_id == proposal_id).order_by(MinorityReport.id)).all()

@router.post("/proposals/{proposal_id}/votes", response_model=VoteOut)
def cast_vote(proposal_id: int, payload: VoteCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposal = _proposal_or_404(db, proposal_id)
    if proposal.status != "open":
        raise HTTPException(409, "Voting is closed for this proposal")
    vote = db.scalar(select(Vote).where(Vote.proposal_id == proposal_id, Vote.user_id == user.id))
    if vote:
        vote.choice = payload.choice
    else:
        vote = Vote(proposal_id=proposal_id, user_id=user.id, choice=payload.choice)
        db.add(vote)
    db.commit()
    db.refresh(vote)
    return vote

@router.get("/proposals/{proposal_id}/results", response_model=ResultsOut)
def results(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    rows = db.execute(select(Vote.choice, func.count(Vote.id)).where(Vote.proposal_id == proposal_id).group_by(Vote.choice)).all()
    counts = dict(rows)
    total = sum(counts.values())
    values = {key: counts.get(key, 0) for key in ("support", "oppose", "abstain")}
    percentages = {key: round(value / total * 100, 1) if total else 0.0 for key, value in values.items()}
    return {"proposal_id": proposal_id, "total": total, **values, "percentages": percentages}

@router.get("/proposals/{proposal_id}/comments", response_model=list[CommentOut])
def list_comments(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    stmt = select(Comment).options(joinedload(Comment.author)).where(Comment.proposal_id == proposal_id).order_by(Comment.created_at.desc())
    return db.scalars(stmt).all()

@router.post("/proposals/{proposal_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(proposal_id: int, payload: CommentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _proposal_or_404(db, proposal_id)
    item = Comment(proposal_id=proposal_id, user_id=user.id, body=payload.body.strip())
    db.add(item)
    db.commit()
    db.refresh(item)
    return db.scalar(select(Comment).options(joinedload(Comment.author)).where(Comment.id == item.id))

@router.patch("/admin/proposals/{proposal_id}/status", response_model=ProposalOut)
def update_status(proposal_id: int, payload: ProposalStatusUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    proposal.status = payload.status
    db.commit()
    db.refresh(proposal)
    return proposal


# Phase C — Conflict classification and mediation
@router.post("/admin/proposals/{proposal_id}/conflicts", response_model=ConflictAssessmentOut, status_code=201)
def classify_conflict(proposal_id: int, payload: ConflictAssessmentCreate, db: Session = Depends(get_db),
                      admin: User = Depends(require_admin)):
    _proposal_or_404(db, proposal_id)
    item = ConflictAssessment(proposal_id=proposal_id, assessed_by=admin.id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/conflicts", response_model=list[ConflictAssessmentOut])
def list_conflicts(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(ConflictAssessment).where(ConflictAssessment.proposal_id == proposal_id).order_by(ConflictAssessment.id)).all()

@router.post("/admin/proposals/{proposal_id}/conflicts/{conflict_id}/resolve", response_model=ConflictAssessmentOut)
def resolve_conflict(proposal_id: int, conflict_id: int, payload: ConflictResolutionIn,
                     db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _proposal_or_404(db, proposal_id)
    item = db.scalar(select(ConflictAssessment).where(ConflictAssessment.id == conflict_id, ConflictAssessment.proposal_id == proposal_id))
    if not item: raise HTTPException(404, "Conflict assessment not found")
    if item.status == "resolved": raise HTTPException(409, "Conflict is already resolved")
    item.status = "resolved"; item.resolution = payload.resolution.strip()
    item.resolved_by = admin.id; item.resolved_at = datetime.now(timezone.utc)
    db.commit(); db.refresh(item)
    return item

# Outreach is deliberately limited to two documented cycles per case.
@router.post("/admin/proposals/{proposal_id}/outreach-cycles", response_model=OutreachCycleOut, status_code=201)
def create_outreach_cycle(proposal_id: int, payload: OutreachCycleCreate, db: Session = Depends(get_db),
                          admin: User = Depends(require_admin)):
    _proposal_or_404(db, proposal_id)
    count = db.scalar(select(func.count(OutreachCycle.id)).where(OutreachCycle.proposal_id == proposal_id)) or 0
    if count >= 2: raise HTTPException(409, "The two-cycle outreach limit has been reached")
    item = OutreachCycle(proposal_id=proposal_id, cycle_number=count + 1, conducted_by=admin.id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/outreach-cycles", response_model=list[OutreachCycleOut])
def list_outreach_cycles(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(OutreachCycle).where(OutreachCycle.proposal_id == proposal_id).order_by(OutreachCycle.cycle_number)).all()

# A formal decision records the authority and legal/administrative basis.
@router.post("/admin/proposals/{proposal_id}/decisions", response_model=DecisionRecordOut, status_code=201)
def create_decision(proposal_id: int, payload: DecisionRecordCreate, db: Session = Depends(get_db),
                    admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    if proposal.workflow_stage not in {"decision_readiness", "decision_recorded"}:
        raise HTTPException(409, "Proposal must reach decision_readiness before a formal decision")
    version = (db.scalar(select(func.max(DecisionRecord.version)).where(DecisionRecord.proposal_id == proposal_id)) or 0) + 1
    item = DecisionRecord(proposal_id=proposal_id, version=version, decided_by=admin.id, **payload.model_dump())
    db.add(item)
    if proposal.workflow_stage == "decision_readiness":
        old = proposal.workflow_stage; proposal.workflow_stage = "decision_recorded"; proposal.workflow_version += 1
        db.add(WorkflowEvent(proposal_id=proposal_id, from_stage=old, to_stage="decision_recorded",
            actor_id=admin.id, reason="Formal decision recorded with responsible authority", version=proposal.workflow_version))
    db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/decisions", response_model=list[DecisionRecordOut])
def list_decisions(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(DecisionRecord).where(DecisionRecord.proposal_id == proposal_id).order_by(DecisionRecord.version)).all()

@router.post("/admin/proposals/{proposal_id}/implementation-plans", response_model=ImplementationPlanOut, status_code=201)
def create_implementation_plan(proposal_id: int, payload: ImplementationPlanCreate, db: Session = Depends(get_db),
                               admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    decision = db.scalar(select(DecisionRecord).where(DecisionRecord.id == payload.decision_id, DecisionRecord.proposal_id == proposal_id))
    if not decision: raise HTTPException(404, "Decision record not found for this proposal")
    if decision.outcome not in {"adopt", "pilot", "budget"}:
        raise HTTPException(409, "This decision outcome does not authorize an implementation plan")
    if proposal.workflow_stage != "decision_recorded":
        raise HTTPException(409, "Proposal must have a recorded decision")
    values = payload.model_dump(exclude={"decision_id"})
    item = ImplementationPlan(proposal_id=proposal_id, decision_id=decision.id, created_by=admin.id, **values)
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/implementation-plans", response_model=list[ImplementationPlanOut])
def list_implementation_plans(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(ImplementationPlan).where(ImplementationPlan.proposal_id == proposal_id).order_by(ImplementationPlan.id)).all()

@router.post("/admin/implementation-plans/{plan_id}/milestones", response_model=MilestoneOut, status_code=201)
def add_milestone(plan_id: int, payload: MilestoneCreate, db: Session = Depends(get_db),
                  admin: User = Depends(require_admin)):
    plan = db.get(ImplementationPlan, plan_id)
    if not plan: raise HTTPException(404, "Implementation plan not found")
    item = ImplementationMilestone(plan_id=plan_id, updated_by=admin.id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/milestones", response_model=list[MilestoneOut])
def list_milestones(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    stmt = select(ImplementationMilestone).join(ImplementationPlan).where(ImplementationPlan.proposal_id == proposal_id).order_by(ImplementationMilestone.due_date)
    return db.scalars(stmt).all()

@router.patch("/admin/milestones/{milestone_id}", response_model=MilestoneOut)
def update_milestone(milestone_id: int, payload: MilestoneUpdate, db: Session = Depends(get_db),
                     admin: User = Depends(require_admin)):
    item = db.get(ImplementationMilestone, milestone_id)
    if not item: raise HTTPException(404, "Milestone not found")
    item.status = payload.status; item.completion_note = payload.completion_note.strip() or None
    item.updated_by = admin.id
    db.commit(); db.refresh(item)
    return item

# Outcome observations and audit reports are separately retained for public accountability.
@router.post("/admin/proposals/{proposal_id}/outcome-metrics", response_model=OutcomeMetricOut, status_code=201)
def record_outcome_metric(proposal_id: int, payload: OutcomeMetricCreate, db: Session = Depends(get_db),
                          admin: User = Depends(require_admin)):
    _proposal_or_404(db, proposal_id)
    if payload.plan_id is not None:
        plan = db.scalar(select(ImplementationPlan).where(ImplementationPlan.id == payload.plan_id, ImplementationPlan.proposal_id == proposal_id))
        if not plan: raise HTTPException(404, "Implementation plan not found for this proposal")
    item = OutcomeMetric(proposal_id=proposal_id, recorded_by=admin.id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/outcome-metrics", response_model=list[OutcomeMetricOut])
def list_outcome_metrics(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(OutcomeMetric).where(OutcomeMetric.proposal_id == proposal_id).order_by(OutcomeMetric.measured_at)).all()

@router.post("/admin/proposals/{proposal_id}/public-audits", response_model=PublicAuditOut, status_code=201)
def create_public_audit(proposal_id: int, payload: PublicAuditCreate, db: Session = Depends(get_db),
                        admin: User = Depends(require_admin)):
    _proposal_or_404(db, proposal_id)
    item = PublicAudit(proposal_id=proposal_id, conducted_by=admin.id, **payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/public-audits", response_model=list[PublicAuditOut])
def list_public_audits(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(PublicAudit).where(PublicAudit.proposal_id == proposal_id, PublicAudit.published.is_(True)).order_by(PublicAudit.id)).all()

# Continue/amend/scale/sunset is a documented, administrator-approved lifecycle review.
@router.post("/admin/proposals/{proposal_id}/lifecycle-reviews", response_model=LifecycleReviewOut, status_code=201)
def create_lifecycle_review(proposal_id: int, payload: LifecycleReviewCreate, db: Session = Depends(get_db),
                            admin: User = Depends(require_admin)):
    proposal = _proposal_or_404(db, proposal_id)
    decision = db.scalar(select(DecisionRecord).where(DecisionRecord.id == payload.decision_id, DecisionRecord.proposal_id == proposal_id))
    if not decision: raise HTTPException(404, "Decision record not found for this proposal")
    item = LifecycleReview(proposal_id=proposal_id, decision_id=decision.id, choice=payload.choice,
                           rationale=payload.rationale.strip(), reviewed_by=admin.id)
    db.add(item)
    if payload.choice == "sunset":
        old = proposal.workflow_stage
        if old != "archived":
            proposal.workflow_stage = "archived"; proposal.workflow_version += 1
            db.add(WorkflowEvent(proposal_id=proposal_id, from_stage=old, to_stage="archived",
                actor_id=admin.id, reason="Lifecycle review approved sunset: " + payload.rationale.strip(),
                version=proposal.workflow_version))
    elif payload.choice in {"continue", "amend", "scale"} and proposal.workflow_stage == "public_audit":
        old = proposal.workflow_stage
        proposal.workflow_stage = "execution_monitoring" if payload.choice in {"continue", "scale"} else "scope_revision"
        proposal.workflow_version += 1
        db.add(WorkflowEvent(proposal_id=proposal_id, from_stage=old, to_stage=proposal.workflow_stage,
            actor_id=admin.id, reason="Lifecycle review: " + payload.choice, version=proposal.workflow_version))
    db.commit(); db.refresh(item)
    return item

@router.get("/proposals/{proposal_id}/lifecycle-reviews", response_model=list[LifecycleReviewOut])
def list_lifecycle_reviews(proposal_id: int, db: Session = Depends(get_db)):
    _proposal_or_404(db, proposal_id)
    return db.scalars(select(LifecycleReview).where(LifecycleReview.proposal_id == proposal_id).order_by(LifecycleReview.id)).all()


# Phase D — privacy export and audit-chain verification
@router.get("/auth/export")
def export_my_data(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposals = db.scalars(select(Proposal).where(Proposal.created_by == user.id)).all()
    votes = db.scalars(select(Vote).where(Vote.user_id == user.id)).all()
    comments = db.scalars(select(Comment).where(Comment.user_id == user.id)).all()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {"id": user.id, "name": user.name, "email": user.email, "created_at": user.created_at},
        "proposals": [{"id": p.id, "title": p.title, "description": p.description,
                       "category": p.category, "status": p.status, "created_at": p.created_at} for p in proposals],
        "votes": [{"proposal_id": v.proposal_id, "choice": v.choice, "created_at": v.created_at,
                   "updated_at": v.updated_at} for v in votes],
        "comments": [{"id": x.id, "proposal_id": x.proposal_id, "body": x.body,
                      "created_at": x.created_at} for x in comments],
    }

@router.get("/admin/audit-integrity")
def verify_audit_integrity(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    import hashlib, json
    records = db.scalars(select(SecurityAuditLog).order_by(SecurityAuditLog.id)).all()
    previous_hash = "0" * 64
    for record in records:
        canonical = json.dumps(record.record_json, sort_keys=True, separators=(",", ":"))
        expected = hashlib.sha256((previous_hash + canonical).encode("utf-8")).hexdigest()
        if record.previous_hash != previous_hash or record.record_hash != expected:
            return {"valid": False, "checked_records": record.id, "failed_record_id": record.id}
        previous_hash = record.record_hash
    return {"valid": True, "checked_records": len(records), "head_hash": previous_hash}
