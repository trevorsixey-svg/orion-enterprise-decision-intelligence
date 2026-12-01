import pytest

from orion.governance import GovernanceStore
from orion.storage import DecisionStore


def _stores(tmp_path):
    path = tmp_path / "governance.sqlite"
    decisions = DecisionStore(path)
    governance = GovernanceStore(path)
    run_id = decisions.save_run("scenario", "Six month base case", {"profit": 12000})
    return decisions, governance, run_id


def test_governance_record_lifecycle_and_audit_trail(tmp_path):
    _, store, run_id = _stores(tmp_path)
    record = store.create(run_id, "A. Analyst", "Finance")
    assert record["status"] == "draft"

    submitted = store.transition(
        record["governance_id"], "submitted", "A. Analyst", "Ready for review"
    )
    assert submitted["status"] == "submitted"
    assert submitted["submitted_by"] == "A. Analyst"

    approved = store.transition(
        record["governance_id"], "approved", "B. Reviewer", "Assumptions reviewed and accepted"
    )
    assert approved["status"] == "approved"
    assert approved["reviewer"] == "B. Reviewer"

    events = store.list_events(record["governance_id"])
    assert [event["action"] for event in events] == [
        "status_approved",
        "status_submitted",
        "record_created",
    ]
    assert store.summary()["approved"] == 1


def test_governance_rejects_invalid_transitions_and_requires_review_note(tmp_path):
    _, store, run_id = _stores(tmp_path)
    record = store.create(run_id, "Owner", "Operations")
    governance_id = record["governance_id"]

    with pytest.raises(ValueError, match="not allowed"):
        store.transition(governance_id, "approved", "Reviewer", "Approve")

    store.transition(governance_id, "submitted", "Owner")
    with pytest.raises(ValueError, match="review note"):
        store.transition(governance_id, "rejected", "Reviewer")

    rejected = store.transition(governance_id, "rejected", "Reviewer", "Evidence is incomplete")
    assert rejected["status"] == "rejected"

    reopened = store.transition(governance_id, "draft", "Owner", "Revised submission")
    assert reopened["status"] == "draft"


def test_governance_assignment_and_approved_lock(tmp_path):
    _, store, run_id = _stores(tmp_path)
    record = store.create(run_id, "Owner", "Operations")
    changed = store.update_assignment(
        record["governance_id"], "New Owner", "Finance", "Administrator"
    )
    assert changed["owner"] == "New Owner"
    assert changed["department"] == "Finance"

    store.transition(record["governance_id"], "submitted", "New Owner")
    store.transition(record["governance_id"], "approved", "Reviewer", "Approved after review")
    with pytest.raises(ValueError, match="locked"):
        store.update_assignment(
            record["governance_id"], "Other Owner", "Risk", "Administrator"
        )


def test_governance_requires_existing_decision_and_unique_record(tmp_path):
    decisions = DecisionStore(tmp_path / "governance.sqlite")
    store = GovernanceStore(tmp_path / "governance.sqlite")
    with pytest.raises(ValueError, match="does not exist"):
        store.create("missing-run", "Owner", "Finance")
    run_id = decisions.save_run("optimisation", "Budget plan", {"budget": 1000})
    store.create(run_id, "Owner", "Finance")
    with pytest.raises(ValueError, match="already exists"):
        store.create(run_id, "Owner", "Finance")
