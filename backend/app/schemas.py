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

class ConflictAssessmentCreate(BaseModel):
    conflict_type: str = Field(pattern="^(value_identity|factual_uncertainty|resource|process|representation|other)$")
    severity: str = Field(pattern="^(low|medium|high)$")
    summary: str = Field(min_length=20, max_length=5000)
    mediation_required: bool = True

class ConflictResolutionIn(BaseModel):
    resolution: str = Field(min_length=20, max_length=5000)

class ConflictAssessmentOut(BaseModel):
    id: int
    proposal_id: int
    assessed_by: int
    conflict_type: str
    severity: str
    summary: str
    mediation_required: bool
    status: str
    resolution: str | None
    resolved_by: int | None
    created_at: datetime
    resolved_at: datetime | None
    model_config = ConfigDict(from_attributes=True)

class OutreachCycleCreate(BaseModel):
    target_group: str = Field(min_length=3, max_length=180)
    method: str = Field(pattern="^(survey|local_forum|open_data|interview|assembly)$")
    objective: str = Field(min_length=20, max_length=3000)
    findings: str = Field(min_length=20, max_length=10000)
    limitations: str = Field(default="", max_length=5000)

class OutreachCycleOut(BaseModel):
    id: int
    proposal_id: int
    cycle_number: int
    target_group: str
    method: str
    objective: str
    findings: str
    limitations: str
    conducted_by: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class DecisionRecordCreate(BaseModel):
    outcome: str = Field(pattern="^(adopt|pilot|budget|no_action|park)$")
    rationale: str = Field(min_length=30, max_length=10000)
    responsible_authority: str = Field(min_length=3, max_length=180)
    authority_basis: str = Field(min_length=10, max_length=3000)
    conditions: str = Field(default="", max_length=5000)

class DecisionRecordOut(BaseModel):
    id: int
    proposal_id: int
    version: int
    outcome: str
    rationale: str
    responsible_authority: str
    authority_basis: str
    decided_by: int
    conditions: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ImplementationPlanCreate(BaseModel):
    decision_id: int
    owner_name: str = Field(min_length=2, max_length=180)
    owner_organization: str = Field(min_length=2, max_length=180)
    objective: str = Field(min_length=20, max_length=5000)
    budget_amount: float = Field(ge=0, le=1000000000000)
    budget_currency: str = Field(default="EGP", pattern="^[A-Z]{3}$")
    funding_source: str = Field(min_length=2, max_length=180)
    start_date: datetime
    target_date: datetime

    @model_validator(mode="after")
    def validate_dates(self):
        if self.target_date <= self.start_date:
            raise ValueError("Target date must be after start date")
        return self

class ImplementationPlanOut(BaseModel):
    id: int
    proposal_id: int
    decision_id: int
    owner_name: str
    owner_organization: str
    objective: str
    budget_amount: float
    budget_currency: str
    funding_source: str
    start_date: datetime
    target_date: datetime
    status: str
    created_by: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class MilestoneCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    deliverable: str = Field(min_length=10, max_length=3000)
    due_date: datetime

class MilestoneUpdate(BaseModel):
    status: str = Field(pattern="^(pending|in_progress|completed|blocked)$")
    completion_note: str = Field(default="", max_length=3000)

class MilestoneOut(BaseModel):
    id: int
    plan_id: int
    title: str
    deliverable: str
    due_date: datetime
    status: str
    completion_note: str | None
    updated_by: int
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class OutcomeMetricCreate(BaseModel):
    plan_id: int | None = None
    name: str = Field(min_length=2, max_length=180)
    unit: str = Field(min_length=1, max_length=40)
    baseline_value: float
    target_value: float
    current_value: float
    source: str = Field(min_length=3, max_length=300)
    measured_at: datetime

class OutcomeMetricOut(BaseModel):
    id: int
    proposal_id: int
    plan_id: int | None
    name: str
    unit: str
    baseline_value: float
    target_value: float
    current_value: float
    source: str
    measured_at: datetime
    recorded_by: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PublicAuditCreate(BaseModel):
    auditor_name: str = Field(min_length=2, max_length=180)
    scope: str = Field(min_length=20, max_length=5000)
    findings: str = Field(min_length=20, max_length=10000)
    recommendations: str = Field(min_length=20, max_length=5000)
    evidence_summary: str = Field(min_length=20, max_length=5000)
    published: bool = False

class PublicAuditOut(BaseModel):
    id: int
    proposal_id: int
    auditor_name: str
    scope: str
    findings: str
    recommendations: str
    evidence_summary: str
    conducted_by: int
    published: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class LifecycleReviewCreate(BaseModel):
    decision_id: int
    choice: str = Field(pattern="^(continue|amend|scale|sunset)$")
    rationale: str = Field(min_length=30, max_length=10000)

class LifecycleReviewOut(BaseModel):
    id: int
    proposal_id: int
    decision_id: int
    choice: str
    rationale: str
    reviewed_by: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
