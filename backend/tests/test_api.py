import os
import uuid

# Respect explicit CI configuration while keeping local test defaults.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_digital_democracy.db")
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-tests")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_propose_vote_and_results():
    email = f"test-{uuid.uuid4().hex}@example.com"
    register = client.post(
        "/api/auth/register",
        json={
            "name": "Test Citizen",
            "email": email,
            "password": "secure-passphrase-123",
        },
    )
    assert register.status_code == 201
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proposal = client.post(
        "/api/proposals",
        headers=headers,
        json={
            "title": "Improve neighborhood lighting",
            "description": "Install energy-efficient street lights on poorly illuminated streets.",
            "category": "Infrastructure",
        },
    )
    assert proposal.status_code == 201
    proposal_id = proposal.json()["id"]

    vote = client.post(
        f"/api/proposals/{proposal_id}/votes",
        headers=headers,
        json={"choice": "support"},
    )
    assert vote.status_code == 200

    results = client.get(f"/api/proposals/{proposal_id}/results")
    assert results.status_code == 200
    assert results.json()["support"] == 1

    updated_vote = client.post(
        f"/api/proposals/{proposal_id}/votes",
        headers=headers,
        json={"choice": "oppose"},
    )
    assert updated_vote.status_code == 200
    final_results = client.get(f"/api/proposals/{proposal_id}/results")
    assert final_results.status_code == 200
    assert final_results.json()["oppose"] == 1
