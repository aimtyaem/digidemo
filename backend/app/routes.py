from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func
from .database import get_db
from .models import User, Proposal, Vote, Comment, WorkflowEvent, EvidenceRecord
from .schemas import UserCreate, LoginIn, TokenOut, UserOut, ProposalCreate, ProposalOut, VoteCreate, VoteOut, ResultsOut, CommentCreate, CommentOut, ProposalStatusUpdate, WorkflowTransitionIn, WorkflowEventOut, EvidenceCreate, EvidenceOut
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
                        workflow_stage="intake", workflow_version=1)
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
    target = payload.to_stage
    if target not in WORKFLOW_STAGES:
        raise HTTPException(422, "Unknown workflow stage")
    if target not in WORKFLOW_TRANSITIONS.get(proposal.workflow_stage, set()):
        raise HTTPException(409, f"Transition from {proposal.workflow_stage} to {target} is not allowed")
    old_stage = proposal.workflow_stage
    proposal.workflow_stage = target
    proposal.workflow_version += 1
    event = WorkflowEvent(proposal_id=proposal.id, from_stage=old_stage, to_stage=target,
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
