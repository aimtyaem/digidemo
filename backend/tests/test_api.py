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
    headers = {"Authorization": f"Bearer {account['access_token']}"}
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
    headers = {"Authorization": f"Bearer {citizen['access_token']}"}
    proposal = create_proposal(headers)
    proposal_id = proposal["id"]

    assert proposal["workflow_stage"] == "intake"
    assert proposal["workflow_version"] == 1
    history = client.get(f"/api/proposals/{proposal_id}/workflow")
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["to_stage"] == "intake"

    denied = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "scope_review", "reason": "Review scope and completeness"})
    assert denied.status_code == 403

    make_admin(citizen["user"]["id"])
    allowed = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "scope_review", "reason": "Review scope and completeness"})
    assert allowed.status_code == 201
    assert allowed.json()["from_stage"] == "intake"
    assert allowed.json()["to_stage"] == "scope_review"
    assert allowed.json()["version"] == 2

    invalid = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "decision_recorded", "reason": "Skip required review gates"})
    assert invalid.status_code == 409
    current = client.get(f"/api/proposals/{proposal_id}")
    assert current.json()["workflow_stage"] == "scope_review"
    assert current.json()["workflow_version"] == 2


def test_evidence_records_and_archived_guard():
    account = register_user()
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    proposal = create_proposal(headers)
    proposal_id = proposal["id"]
    evidence = client.post(f"/api/proposals/{proposal_id}/evidence", headers=headers, json={
        "title": "Municipal lighting survey",
        "source_url": "https://example.org/survey",
        "publisher": "Community Research Group",
        "claim": "The survey identifies streets with inadequate nighttime lighting.",
        "limitations": "Sample covers only participating households."
    })
    assert evidence.status_code == 201
    assert evidence.json()["submitted_by"] == account["user"]["id"]
    listed = client.get(f"/api/proposals/{proposal_id}/evidence")
    assert listed.status_code == 200 and len(listed.json()) == 1

    make_admin(account["user"]["id"])
    archived = client.post(f"/api/admin/proposals/{proposal_id}/workflow/transitions",
        headers=headers, json={"to_stage": "archived", "reason": "Case parked after scope review"})
    assert archived.status_code == 201
    rejected = client.post(f"/api/proposals/{proposal_id}/evidence", headers=headers, json={
        "title": "Additional report",
        "claim": "A second source provides supporting observations."
    })
    assert rejected.status_code == 409
