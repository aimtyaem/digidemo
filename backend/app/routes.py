from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func
from .database import get_db
from .models import User, Proposal, Vote, Comment
from .schemas import UserCreate, LoginIn, TokenOut, UserOut, ProposalCreate, ProposalOut, VoteCreate, VoteOut, ResultsOut, CommentCreate, CommentOut, ProposalStatusUpdate
from .security import hash_password, verify_password, create_access_token
from .deps import get_current_user, require_admin

router = APIRouter(prefix="/api")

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
                        category=payload.category.strip(), created_by=user.id)
    db.add(proposal)
    db.commit()
    db.refresh(proposal)
    return proposal

@router.get("/proposals/{proposal_id}", response_model=ProposalOut)
def get_proposal(proposal_id: int, db: Session = Depends(get_db)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    return proposal

@router.post("/proposals/{proposal_id}/votes", response_model=VoteOut)
def cast_vote(proposal_id: int, payload: VoteCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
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
    if not db.get(Proposal, proposal_id):
        raise HTTPException(404, "Proposal not found")
    rows = db.execute(select(Vote.choice, func.count(Vote.id)).where(Vote.proposal_id == proposal_id).group_by(Vote.choice)).all()
    counts = dict(rows)
    total = sum(counts.values())
    values = {key: counts.get(key, 0) for key in ("support", "oppose", "abstain")}
    percentages = {key: round(value / total * 100, 1) if total else 0.0 for key, value in values.items()}
    return {"proposal_id": proposal_id, "total": total, **values, "percentages": percentages}

@router.get("/proposals/{proposal_id}/comments", response_model=list[CommentOut])
def list_comments(proposal_id: int, db: Session = Depends(get_db)):
    if not db.get(Proposal, proposal_id):
        raise HTTPException(404, "Proposal not found")
    stmt = select(Comment).options(joinedload(Comment.author)).where(Comment.proposal_id == proposal_id).order_by(Comment.created_at.desc())
    return db.scalars(stmt).all()

@router.post("/proposals/{proposal_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(proposal_id: int, payload: CommentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.get(Proposal, proposal_id):
        raise HTTPException(404, "Proposal not found")
    item = Comment(proposal_id=proposal_id, user_id=user.id, body=payload.body.strip())
    db.add(item)
    db.commit()
    db.refresh(item)
    return db.scalar(select(Comment).options(joinedload(Comment.author)).where(Comment.id == item.id))

@router.patch("/admin/proposals/{proposal_id}/status", response_model=ProposalOut)
def update_status(proposal_id: int, payload: ProposalStatusUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    proposal.status = payload.status
    db.commit()
    db.refresh(proposal)
    return proposal
