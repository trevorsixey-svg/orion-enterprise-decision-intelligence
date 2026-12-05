"""SQLite persistence for ORION decision runs."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


class DecisionStore:
    """Small durable store for scenario and optimisation results."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        configured = database_path or os.getenv("ORION_DB_PATH", "data/orion_decisions.db")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS decision_runs (
                    run_id TEXT PRIMARY KEY,
                    run_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_decision_runs_created ON decision_runs(created_at)"
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection and always close it."""
        connection = sqlite3.connect(self.path, timeout=15)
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
    def _json_default(value: Any) -> Any:
        if hasattr(value, "item"):
            return value.item()
        return str(value)

    def save_run(self, run_type: str, title: str, payload: dict[str, Any]) -> str:
        run_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO decision_runs (run_id, run_type, created_at, title, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    run_type,
                    created_at,
                    title,
                    json.dumps(payload, default=self._json_default),
                ),
            )
        return run_id

    def list_runs(
        self,
        limit: int = 50,
        run_type: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        """List recent runs with optional exact type and literal text filters."""
        safe_limit = max(1, min(int(limit), 200))
        clauses: list[str] = []
        parameters: list[Any] = []
        if run_type and run_type.strip().lower() not in {"", "all"}:
            clauses.append("run_type = ?")
            parameters.append(run_type.strip().lower())
        if search and search.strip():
            term = search.strip()[:120].lower()
            clauses.append("(instr(lower(title), ?) > 0 OR instr(lower(run_id), ?) > 0)")
            parameters.extend([term, term])
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        parameters.append(safe_limit)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT run_id, run_type, created_at, title
                FROM decision_runs{where}
                ORDER BY created_at DESC LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [dict(row) for row in rows]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM decision_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        record = dict(row)
        record["payload"] = json.loads(record.pop("payload_json"))
        return record
