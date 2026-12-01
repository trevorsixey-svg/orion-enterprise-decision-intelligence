from fastapi.testclient import TestClient

import orion.api as api_module
from orion.governance import GovernanceStore
from orion.storage import DecisionStore


def test_governance_api_create_submit_approve_and_audit(tmp_path):
    database = tmp_path / "governance-api.sqlite"
    api_module.store = DecisionStore(database)
    api_module.governance_store = GovernanceStore(database)
    run_id = api_module.store.save_run("scenario", "Annual plan", {"profit": 42000})
    client = TestClient(api_module.app)

    created = client.post(
        "/governance",
        json={"run_id": run_id, "owner": "Finance Lead", "department": "Finance"},
    )
    assert created.status_code == 200
    record = created.json()
    governance_id = record["governance_id"]

    summary = client.get("/governance/summary").json()
    assert summary["draft"] == 1
    assert summary["total"] == 1

    submitted = client.post(
        f"/governance/{governance_id}/transition",
        json={"status": "submitted", "actor": "Finance Lead", "note": "Ready for review"},
    )
    assert submitted.status_code == 200
    approved = client.post(
        f"/governance/{governance_id}/transition",
        json={
            "status": "approved",
            "actor": "CFO",
            "note": "Reviewed assumptions and accepted the decision.",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["reviewer"] == "CFO"
    events = client.get(f"/governance/{governance_id}/events").json()
    assert len(events) == 3


def test_governance_api_rejects_invalid_transitions(tmp_path):
    database = tmp_path / "governance-invalid.sqlite"
    api_module.store = DecisionStore(database)
    api_module.governance_store = GovernanceStore(database)
    run_id = api_module.store.save_run("optimisation", "Budget", {"budget": 1000})
    client = TestClient(api_module.app)
    created = client.post(
        "/governance",
        json={"run_id": run_id, "owner": "Owner", "department": "Operations"},
    )
    governance_id = created.json()["governance_id"]
    response = client.post(
        f"/governance/{governance_id}/transition",
        json={"status": "approved", "actor": "Reviewer", "note": "Approve"},
    )
    assert response.status_code == 422
