"""Decision ownership, approval workflow and audit trail for ORION AI."""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

VALID_STATUSES = {"draft", "submitted", "approved", "rejected"}
TRANSITIONS = {
    "draft": {"submitted"},
    "submitted": {"approved", "rejected"},
    "rejected": {"draft"},
    "approved": set(),
}


class GovernanceStore:
    """SQLite decision-governance register; identity fields are self-attested, not authenticated."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        configured = database_path or os.getenv("ORION_DB_PATH", "data/orion_decisions.db")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS decision_governance (
                    governance_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL UNIQUE,
                    owner TEXT NOT NULL,
                    department TEXT NOT NULL,
                    status TEXT NOT NULL,
                    submitted_by TEXT,
                    reviewer TEXT,
                    review_note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES decision_runs(run_id)
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_governance_status ON decision_governance(status, updated_at)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS governance_audit_events (
                    event_id TEXT PRIMARY KEY,
                    governance_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_governance_audit ON governance_audit_events(governance_id, occurred_at)"
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection and always close it."""
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _event(
        connection: sqlite3.Connection,
        governance_id: str,
        run_id: str,
        action: str,
        actor: str,
        details: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            INSERT INTO governance_audit_events
                (event_id, governance_id, run_id, action, actor, occurred_at, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                governance_id,
                run_id,
                action,
                actor[:120],
                datetime.now(UTC).isoformat(),
                json.dumps(details, sort_keys=True, default=str),
            ),
        )

    @staticmethod
    def _record(row: sqlite3.Row) -> dict[str, Any]:
        return dict(row)

    def create(self, run_id: str, owner: str, department: str) -> dict[str, Any]:
        owner = owner.strip()[:120]
        department = department.strip()[:120]
        if not owner or not department:
            raise ValueError("Decision owner and department are required.")
        now = datetime.now(UTC).isoformat()
        governance_id = str(uuid4())
        with self._connect() as connection:
            if not connection.execute(
                "SELECT 1 FROM decision_runs WHERE run_id = ?", (run_id,)
            ).fetchone():
                raise ValueError("The selected decision run does not exist.")
            if connection.execute(
                "SELECT 1 FROM decision_governance WHERE run_id = ?", (run_id,)
            ).fetchone():
                raise ValueError("A governance record already exists for this decision.")
            connection.execute(
                """
                INSERT INTO decision_governance
                    (governance_id, run_id, owner, department, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'draft', ?, ?)
                """,
                (governance_id, run_id, owner, department, now, now),
            )
            self._event(
                connection, governance_id, run_id, "record_created", owner,
                {"owner": owner, "department": department, "status": "draft"},
            )
        return self.get(governance_id)  # type: ignore[return-value]

    def list_records(self, status: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        clauses: list[str] = []
        params: list[Any] = []
        if status and status.lower() != "all":
            if status.lower() not in VALID_STATUSES:
                raise ValueError("Unknown governance status.")
            clauses.append("g.status = ?")
            params.append(status.lower())
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        params.append(safe_limit)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT g.*, r.run_type, r.title AS decision_title, r.created_at AS run_created_at
                FROM decision_governance g
                JOIN decision_runs r ON r.run_id = g.run_id
                {where}
                ORDER BY g.updated_at DESC LIMIT ?
                """,
                params,
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, governance_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM decision_governance WHERE governance_id = ?",
                (governance_id,),
            ).fetchone()
        return dict(row) if row else None

    def transition(
        self,
        governance_id: str,
        target_status: str,
        actor: str,
        note: str = "",
    ) -> dict[str, Any]:
        target = target_status.strip().lower()
        actor = actor.strip()[:120]
        note = note.strip()[:1000]
        if target not in VALID_STATUSES:
            raise ValueError("Unknown decision status.")
        if not actor:
            raise ValueError("An actor name is required for the audit record.")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM decision_governance WHERE governance_id = ?",
                (governance_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Governance record not found.")
            current = row["status"]
            if target not in TRANSITIONS[current]:
                raise ValueError(f"Transition from {current} to {target} is not allowed.")
            if target in {"approved", "rejected"} and not note:
                raise ValueError("A review note is required for approval or rejection.")
            now = datetime.now(UTC).isoformat()
            reviewer = actor if target in {"approved", "rejected"} else row["reviewer"]
            submitted_by = actor if target == "submitted" else row["submitted_by"]
            connection.execute(
                """
                UPDATE decision_governance
                SET status = ?, submitted_by = ?, reviewer = ?, review_note = ?, updated_at = ?
                WHERE governance_id = ?
                """,
                (target, submitted_by, reviewer, note, now, governance_id),
            )
            self._event(
                connection,
                governance_id,
                row["run_id"],
                f"status_{target}",
                actor,
                {"from": current, "to": target, "note": note},
            )
        return self.get(governance_id)  # type: ignore[return-value]

    def update_assignment(
        self, governance_id: str, owner: str, department: str, actor: str
    ) -> dict[str, Any]:
        owner = owner.strip()[:120]
        department = department.strip()[:120]
        actor = actor.strip()[:120]
        if not owner or not department or not actor:
            raise ValueError("Owner, department and actor are required.")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM decision_governance WHERE governance_id = ?",
                (governance_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Governance record not found.")
            if row["status"] == "approved":
                raise ValueError("Approved decisions are locked against reassignment.")
            connection.execute(
                """
                UPDATE decision_governance
                SET owner = ?, department = ?, updated_at = ?
                WHERE governance_id = ?
                """,
                (owner, department, datetime.now(UTC).isoformat(), governance_id),
            )
            self._event(
                connection,
                governance_id,
                row["run_id"],
                "assignment_updated",
                actor,
                {"previous_owner": row["owner"], "owner": owner,
                 "previous_department": row["department"], "department": department},
            )
        return self.get(governance_id)  # type: ignore[return-value]

    def list_events(self, governance_id: str, limit: int = 200) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM governance_audit_events
                WHERE governance_id = ?
                ORDER BY occurred_at DESC LIMIT ?
                """,
                (governance_id, safe_limit),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "governance_id": row["governance_id"],
                "run_id": row["run_id"],
                "action": row["action"],
                "actor": row["actor"],
                "occurred_at": row["occurred_at"],
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]

    def summary(self) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) AS total FROM decision_governance GROUP BY status"
            ).fetchall()
        result = {status: 0 for status in VALID_STATUSES}
        for row in rows:
            result[row["status"]] = int(row["total"])
        result["total"] = sum(result.values())
        return result
