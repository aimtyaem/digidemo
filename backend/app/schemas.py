from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, model_validator

class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(from_attributes=True)

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class ProposalCreate(BaseModel):
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=20, max_length=10000)
    category: str = Field(min_length=2, max_length=60)

class ProposalStatusUpdate(BaseModel):
    status: str = Field(pattern="^(open|under_review|closed|implemented)$")

class WorkflowTransitionIn(BaseModel):
    to_stage: str = Field(min_length=3, max_length=40)
    reason: str = Field(min_length=10, max_length=2000)

class WorkflowEventOut(BaseModel):
    id: int
    from_stage: str | None
    to_stage: str
    actor_id: int
    reason: str
    version: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class EvidenceCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    source_url: HttpUrl | None = None
    publisher: str | None = Field(default=None, max_length=180)
    published_at: datetime | None = None
    claim: str = Field(min_length=10, max_length=10000)
    limitations: str = Field(default="", max_length=5000)
    metadata: dict = Field(default_factory=dict)

class EvidenceOut(BaseModel):
    id: int
    proposal_id: int
    submitted_by: int
    title: str
    source_url: str | None
    publisher: str | None
    published_at: datetime | None
    claim: str
    limitations: str
    metadata_json: dict
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ProposalOut(BaseModel):
    id: int
    title: str
    description: str
    category: str
    status: str
    workflow_stage: str
    workflow_version: int
    content_version: int
    quorum_minimum: int
    consensus_high_threshold: float
    consensus_medium_threshold: float
    created_by: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class DeliberationConfigIn(BaseModel):
    quorum_minimum: int = Field(ge=1, le=1000000)
    consensus_high_threshold: float = Field(ge=0.5, le=1.0)
    consensus_medium_threshold: float = Field(ge=0.0, le=0.99)

    @model_validator(mode="after")
    def validate_thresholds(self):
        if self.consensus_medium_threshold >= self.consensus_high_threshold:
            raise ValueError("Medium threshold must be lower than high threshold")
        return self

class ConsensusOut(BaseModel):
    proposal_id: int
    total_participants: int
    support: int
    oppose: int
    abstain: int
    decisive_votes: int
    quorum_minimum: int
    quorum_met: bool
    support_ratio: float
    oppose_ratio: float
    consensus_indicator: float
    leading_position: str
    band: str
    high_threshold: float
    medium_threshold: float
    formula: str
    abstention_policy: str
    limitation: str

class AmendmentCreate(BaseModel):
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=20, max_length=10000)
    change_summary: str = Field(min_length=10, max_length=3000)

class AmendmentReviewIn(BaseModel):
    decision: str = Field(pattern="^(accepted|rejected)$")
    reason: str = Field(min_length=10, max_length=2000)

class AmendmentOut(BaseModel):
    id: int
    proposal_id: int
    proposed_by: int
    version: int
    title: str
    description: str
    change_summary: str
    status: str
    reviewed_by: int | None
    review_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None
    model_config = ConfigDict(from_attributes=True)

class MinorityReportCreate(BaseModel):
    position: str = Field(pattern="^(support|oppose|abstain|alternative)$")
    rationale: str = Field(min_length=20, max_length=10000)

class MinorityReportOut(BaseModel):
    id: int
    proposal_id: int
    submitted_by: int
    position: str
    rationale: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class VoteCreate(BaseModel):
    choice: str = Field(pattern="^(support|oppose|abstain)$")

class VoteOut(BaseModel):
    id: int
    proposal_id: int
    choice: str
    model_config = ConfigDict(from_attributes=True)

class ResultsOut(BaseModel):
    proposal_id: int
    total: int
    support: int
    oppose: int
    abstain: int
    percentages: dict[str, float]

class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

class CommentOut(BaseModel):
    id: int
    body: str
    created_at: datetime
    author: UserOut
    model_config = ConfigDict(from_attributes=True)
