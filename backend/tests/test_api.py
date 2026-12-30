import os
import uuid

# Respect explicit CI configuration while keeping local test defaults.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_digital_democracy.db")
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-tests")

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import User

client = TestClient(app)


def register_user(name="Test Citizen"):
    email = f"test-{uuid.uuid4().hex}@example.com"
    response = client.post("/api/auth/register", json={
        "name": name, "email": email, "password": "secure-passphrase-123"
    })
    assert response.status_code == 201
    return response.json()


def auth(account):
    return {"Authorization": f"Bearer {account['access_token']}"}


def make_admin(user_id):
    with SessionLocal() as db:
        user = db.get(User, user_id)
        user.role = "admin"
        db.commit()


def create_proposal(headers):
    response = client.post("/api/proposals", headers=headers, json={
        "title": "Improve neighborhood lighting",
        "description": "Install energy-efficient street lights on poorly illuminated streets.",
        "category": "Infrastructure",
    })
    assert response.status_code == 201
    return response.json()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_propose_vote_and_results():
    account = register_user()
    headers = auth(account)
    proposal = create_proposal(headers)
    proposal_id = proposal["id"]
    vote = client.post(f"/api/proposals/{proposal_id}/votes", headers=headers, json={"choice": "support"})
    assert vote.status_code == 200
    results = client.get(f"/api/proposals/{proposal_id}/results")
    assert results.status_code == 200 and results.json()["support"] == 1
    updated_vote = client.post(f"/api/proposals/{proposal_id}/votes", headers=headers, json={"choice": "oppose"})
    assert updated_vote.status_code == 200
    final_results = client.get(f"/api/proposals/{proposal_id}/results")
    assert final_results.status_code == 200 and final_results.json()["oppose"] == 1


def test_workflow_initial_event_and_admin_transition():
    citizen = register_user()
    headers = auth(citizen)
    proposal = create_proposal(headers)
    proposal_id = proposal["id"]
    assert proposal["workflow_stage"] == "intake"
    assert proposal["workflow_version"] == 1
    history = client.get(f"/api/proposals/{proposal_id}/workflow")
    assert history.status_code == 200 and len(history.json()) == 1
    assert history.json()[0]["to_stage"] == "intake"
    denied = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "scope_review", "reason": "Review scope and completeness"})
    assert denied.status_code == 403
    make_admin(citizen["user"]["id"])
    allowed = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "scope_review", "reason": "Review scope and completeness"})
    assert allowed.status_code == 201 and allowed.json()["version"] == 2
    invalid = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "decision_recorded", "reason": "Skip required review gates"})
    assert invalid.status_code == 409


def test_evidence_records_and_archived_guard():
    account = register_user()
    headers = auth(account)
    proposal = create_proposal(headers)
    proposal_id = proposal["id"]
    evidence = client.post(f"/api/proposals/{proposal_id}/evidence", headers=headers, json={
        "title": "Municipal lighting survey", "source_url": "https://example.org/survey",
        "publisher": "Community Research Group",
        "claim": "The survey identifies streets with inadequate nighttime lighting.",
        "limitations": "Sample covers only participating households."
    })
    assert evidence.status_code == 201
    assert evidence.json()["submitted_by"] == account["user"]["id"]
    assert len(client.get(f"/api/proposals/{proposal_id}/evidence").json()) == 1
    make_admin(account["user"]["id"])
    archived = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "archived", "reason": "Case parked after scope review"})
    assert archived.status_code == 201
    rejected = client.post(f"/api/proposals/{proposal_id}/evidence", headers=headers, json={
        "title": "Additional report", "claim": "A second source provides supporting observations."
    })
    assert rejected.status_code == 409


def test_configurable_quorum_and_transparent_consensus():
    admin = register_user()
    citizen2 = register_user()
    citizen3 = register_user()
    citizen4 = register_user()
    headers = auth(admin)
    proposal = create_proposal(headers)
    pid = proposal["id"]
    make_admin(admin["user"]["id"])

    config = client.patch(f"/api/admin/proposals/{pid}/deliberation-config", headers=headers, json={
        "quorum_minimum": 4, "consensus_high_threshold": 0.8, "consensus_medium_threshold": 0.6
    })
    assert config.status_code == 200
    assert config.json()["quorum_minimum"] == 4
    invalid_config = client.patch(f"/api/admin/proposals/{pid}/deliberation-config", headers=headers, json={
        "quorum_minimum": 2, "consensus_high_threshold": 0.6, "consensus_medium_threshold": 0.7
    })
    assert invalid_config.status_code == 422

    for account, choice in [(admin, "support"), (citizen2, "support"),
                            (citizen3, "oppose"), (citizen4, "abstain")]:
        response = client.post(f"/api/proposals/{pid}/votes", headers=auth(account), json={"choice": choice})
        assert response.status_code == 200

    result = client.get(f"/api/proposals/{pid}/consensus")
    assert result.status_code == 200
    data = result.json()
    assert data["total_participants"] == 4 and data["quorum_met"] is True
    assert data["decisive_votes"] == 3
    assert data["support_ratio"] == 0.6667
    assert data["oppose_ratio"] == 0.3333
    assert data["consensus_indicator"] == 0.6667
    assert data["leading_position"] == "support"
    assert data["band"] == "medium"
    assert "abstentions count" in data["abstention_policy"].lower()

    # One participant below the configured quorum must not receive a consensus band.
    other = create_proposal(headers)
    low = client.get(f"/api/proposals/{other['id']}/consensus").json()
    assert low["quorum_met"] is False
    assert low["band"] == "insufficient_quorum"


def test_amendment_versions_admin_review_and_minority_report():
    proposer = register_user()
    admin = register_user()
    headers = auth(proposer)
    proposal = create_proposal(headers)
    pid = proposal["id"]

    amendment = client.post(f"/api/proposals/{pid}/amendments", headers=headers, json={
        "title": "Improve neighborhood lighting with solar fixtures",
        "description": "Install solar-powered street lights on poorly illuminated streets and publish maintenance data.",
        "change_summary": "Adds solar fixtures and public maintenance reporting."
    })
    assert amendment.status_code == 201
    assert amendment.json()["version"] == 1
    assert amendment.json()["status"] == "proposed"

    denied = client.post(f"/api/admin/proposals/{pid}/amendments/{amendment.json()['id']}/review",
        headers=headers, json={"decision": "accepted", "reason": "Reviewed and accepted for consultation."})
    assert denied.status_code == 403

    make_admin(admin["user"]["id"])
    admin_headers = auth(admin)
    reviewed = client.post(f"/api/admin/proposals/{pid}/amendments/{amendment.json()['id']}/review",
        headers=admin_headers, json={"decision": "accepted", "reason": "Reviewed and accepted for consultation."})
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "accepted"
    current = client.get(f"/api/proposals/{pid}").json()
    assert current["content_version"] == 2
    assert current["title"] == amendment.json()["title"]
    duplicate_review = client.post(f"/api/admin/proposals/{pid}/amendments/{amendment.json()['id']}/review",
        headers=admin_headers, json={"decision": "rejected", "reason": "Second review should not be possible."})
    assert duplicate_review.status_code == 409

    report = client.post(f"/api/proposals/{pid}/minority-reports", headers=headers, json={
        "position": "oppose",
        "rationale": "The proposed installation may create maintenance costs that have not been assessed."
    })
    assert report.status_code == 201
    reports = client.get(f"/api/proposals/{pid}/minority-reports")
    assert reports.status_code == 200
    assert len(reports.json()) == 1 and reports.json()[0]["position"] == "oppose"


def test_phase_c_conflict_mediation_and_two_outreach_cycles():
    citizen = register_user()
    admin = register_user()
    headers = auth(citizen)
    proposal = create_proposal(headers)
    pid = proposal["id"]
    conflict_payload = {
        "conflict_type": "factual_uncertainty", "severity": "medium",
        "summary": "Residents disagree about the measured nighttime illumination levels.",
        "mediation_required": True
    }
    denied = client.post(f"/api/admin/proposals/{pid}/conflicts", headers=headers, json=conflict_payload)
    assert denied.status_code == 403
    make_admin(admin["user"]["id"])
    admin_headers = auth(admin)
    created = client.post(f"/api/admin/proposals/{pid}/conflicts", headers=admin_headers, json=conflict_payload)
    assert created.status_code == 201 and created.json()["status"] == "open"
    conflict_id = created.json()["id"]
    resolved = client.post(f"/api/admin/proposals/{pid}/conflicts/{conflict_id}/resolve",
        headers=admin_headers, json={"resolution": "A facilitated review agreed on a shared measurement protocol."})
    assert resolved.status_code == 200 and resolved.json()["status"] == "resolved"

    cycle_payload = {
        "target_group": "Residents of the eastern neighborhood",
        "method": "local_forum",
        "objective": "Gather feedback from residents who were not represented in the first consultation.",
        "findings": "Participants requested clearer maintenance responsibilities and a published schedule.",
        "limitations": "Attendance was voluntary and does not represent all residents."
    }
    first = client.post(f"/api/admin/proposals/{pid}/outreach-cycles", headers=admin_headers, json=cycle_payload)
    second = client.post(f"/api/admin/proposals/{pid}/outreach-cycles", headers=admin_headers, json=cycle_payload)
    third = client.post(f"/api/admin/proposals/{pid}/outreach-cycles", headers=admin_headers, json=cycle_payload)
    assert first.status_code == 201 and first.json()["cycle_number"] == 1
    assert second.status_code == 201 and second.json()["cycle_number"] == 2
    assert third.status_code == 409
    assert len(client.get(f"/api/proposals/{pid}/outreach-cycles").json()) == 2


def test_phase_c_decision_plan_milestones_metrics_audit_and_lifecycle():
    citizen = register_user()
    admin = register_user()
    headers = auth(citizen)
    proposal = create_proposal(headers)
    pid = proposal["id"]
    make_admin(admin["user"]["id"])
    admin_headers = auth(admin)

    # Put the case at the explicit decision gate for this focused API test.
    with SessionLocal() as db:
        from app.models import Proposal
        item = db.get(Proposal, pid)
        item.workflow_stage = "decision_readiness"
        db.commit()

    decision = client.post(f"/api/admin/proposals/{pid}/decisions", headers=admin_headers, json={
        "outcome": "pilot",
        "rationale": "A limited pilot is justified by the consultation and available evidence, subject to public monitoring.",
        "responsible_authority": "Mansoura Municipal Authority",
        "authority_basis": "Subject to the authority's verified statutory mandate and budget approval.",
        "conditions": "Publish procurement and maintenance milestones."
    })
    assert decision.status_code == 201
    decision_id = decision.json()["id"]
    assert client.get(f"/api/proposals/{pid}").json()["workflow_stage"] == "decision_recorded"

    plan = client.post(f"/api/admin/proposals/{pid}/implementation-plans", headers=admin_headers, json={
        "decision_id": decision_id, "owner_name": "Project Delivery Lead",
        "owner_organization": "Municipal Public Works Department",
        "objective": "Install and evaluate a limited set of energy-efficient street lights.",
        "budget_amount": 250000, "budget_currency": "EGP", "funding_source": "Approved municipal pilot allocation",
        "start_date": "2027-01-15T00:00:00Z", "target_date": "2027-06-30T00:00:00Z"
    })
    assert plan.status_code == 201
    plan_id = plan.json()["id"]

    milestone = client.post(f"/api/admin/implementation-plans/{plan_id}/milestones", headers=admin_headers, json={
        "title": "Complete site survey", "deliverable": "Publish a georeferenced baseline survey and site selection note.",
        "due_date": "2027-02-15T00:00:00Z"
    })
    assert milestone.status_code == 201
    updated = client.patch(f"/api/admin/milestones/{milestone.json()['id']}", headers=admin_headers, json={
        "status": "completed", "completion_note": "Survey report published for public review."
    })
    assert updated.status_code == 200 and updated.json()["status"] == "completed"

    metric = client.post(f"/api/admin/proposals/{pid}/outcome-metrics", headers=admin_headers, json={
        "plan_id": plan_id, "name": "Streetlight coverage", "unit": "percent",
        "baseline_value": 45, "target_value": 80, "current_value": 62,
        "source": "Published municipal site inspection dataset",
        "measured_at": "2027-04-01T00:00:00Z"
    })
    assert metric.status_code == 201
    assert client.get(f"/api/proposals/{pid}/outcome-metrics").json()[0]["current_value"] == 62

    audit = client.post(f"/api/admin/proposals/{pid}/public-audits", headers=admin_headers, json={
        "auditor_name": "Independent Civic Review Panel",
        "scope": "Review delivery milestones, procurement transparency, and observed coverage.",
        "findings": "The first milestone is complete and measured coverage is below the final target.",
        "recommendations": "Publish remaining site-level observations and explain schedule variance.",
        "evidence_summary": "Review used the site survey, milestone record, and published coverage dataset.",
        "published": True
    })
    assert audit.status_code == 201
    assert len(client.get(f"/api/proposals/{pid}/public-audits").json()) == 1

    lifecycle = client.post(f"/api/admin/proposals/{pid}/lifecycle-reviews", headers=admin_headers, json={
        "decision_id": decision_id, "choice": "amend",
        "rationale": "Revise the rollout sequence because observed coverage is below target and more evidence is needed."
    })
    assert lifecycle.status_code == 201
    assert client.get(f"/api/proposals/{pid}/lifecycle-reviews").json()[0]["choice"] == "amend"


def test_phase_c_decision_and_implementation_authorization_guards():
    citizen = register_user()
    headers = auth(citizen)
    proposal = create_proposal(headers)
    pid = proposal["id"]
    denied = client.post(f"/api/admin/proposals/{pid}/decisions", headers=headers, json={
        "outcome": "adopt", "rationale": "This decision should not be accepted from an ordinary citizen.",
        "responsible_authority": "Municipal Authority",
        "authority_basis": "Authority basis to be confirmed by the relevant office."
    })
    assert denied.status_code == 403
    make_admin(citizen["user"]["id"])
    admin_headers = auth(citizen)
    premature = client.post(f"/api/admin/proposals/{pid}/decisions", headers=admin_headers, json={
        "outcome": "adopt", "rationale": "The proposal is not yet at the decision readiness stage.",
        "responsible_authority": "Municipal Authority",
        "authority_basis": "Authority basis to be confirmed by the relevant office."
    })
    assert premature.status_code == 409


def test_phase_d_readiness_security_headers_and_private_export():
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-request-id")

    account = register_user()
    headers = auth(account)
    proposal = create_proposal(headers)
    exported = client.get("/api/auth/export", headers=headers)
    assert exported.status_code == 200
    data = exported.json()
    assert data["account"]["email"] == account["user"]["email"]
    assert any(item["id"] == proposal["id"] for item in data["proposals"])
    assert "password_hash" not in data["account"]


def test_phase_d_admin_audit_chain_verification():
    account = register_user()
    headers = auth(account)
    proposal = create_proposal(headers)
    make_admin(account["user"]["id"])
    # Admin write is recorded by the security audit middleware.
    response = client.post(f"/api/admin/proposals/{proposal['id']}/workflow/transitions",
        headers=headers, json={"to_stage": "scope_review", "reason": "Start the documented scope review."})
    assert response.status_code == 201
    integrity = client.get("/api/admin/audit-integrity", headers=headers)
    assert integrity.status_code == 200
    assert integrity.json()["valid"] is True
    assert integrity.json()["checked_records"] >= 1


def test_phase_d_production_configuration_rejects_unsafe_defaults():
    from pydantic import ValidationError
    from app.config import Settings
    try:
        Settings(environment="production", database_url="sqlite:///./prod.db",
                 jwt_secret="development-only-change-me", cors_origins="*")
        assert False, "unsafe production settings must be rejected"
    except ValidationError:
        pass
