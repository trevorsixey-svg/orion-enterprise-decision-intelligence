"""Validated, versioned customer-dataset ingestion and provenance for ORION AI."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
import pandas as pd

from orion.predictive import FEATURES

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_DATASET_ROWS = 25_000
MAX_DATASET_COLUMNS = 60


def validate_customer_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate a customer-level churn dataset without silently imputing or dropping rows."""
    if frame.empty:
        raise ValueError("The uploaded dataset is empty.")
    if len(frame) > MAX_DATASET_ROWS:
        raise ValueError(f"Datasets are limited to {MAX_DATASET_ROWS:,} rows.")
    if len(frame.columns) > MAX_DATASET_COLUMNS:
        raise ValueError(f"Datasets are limited to {MAX_DATASET_COLUMNS} columns.")

    result = frame.copy()
    result.columns = [str(column).strip() for column in result.columns]
    if len(set(result.columns)) != len(result.columns):
        raise ValueError("Column names must be unique after trimming whitespace.")

    required = set(FEATURES + ["churn"])
    missing = sorted(required - set(result.columns))
    if missing:
        raise ValueError(f"Missing required predictive columns: {', '.join(missing)}")

    for column in FEATURES + ["churn"]:
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any():
            raise ValueError(f"Column '{column}' contains missing or non-numeric values.")
        if not np.isfinite(result[column].to_numpy(dtype=float)).all():
            raise ValueError(f"Column '{column}' contains infinite values.")

    if not set(result["churn"].unique()).issubset({0, 1}) or result["churn"].nunique() != 2:
        raise ValueError("The churn target must contain both binary classes: 0 and 1.")
    if result["churn"].value_counts().min() < 10:
        raise ValueError("At least 10 records are required in each churn class.")

    for column in ["discount_exposure", "campaign_treatment"]:
        if column in result.columns and not set(result[column].unique()).issubset({0, 1}):
            raise ValueError(f"Column '{column}' must contain only 0 and 1.")

    if "profit_12m" in result.columns:
        result["profit_12m"] = pd.to_numeric(result["profit_12m"], errors="coerce")
        if result["profit_12m"].isna().any() or not np.isfinite(
            result["profit_12m"].to_numpy(dtype=float)
        ).all():
            raise ValueError("Column 'profit_12m' contains missing or invalid values.")

    if "customer_id" not in result.columns:
        result.insert(0, "customer_id", [f"UPLOAD-{index:06d}" for index in range(1, len(result) + 1)])
    else:
        result["customer_id"] = result["customer_id"].astype(str).str.strip()
        if result["customer_id"].eq("").any() or result["customer_id"].duplicated().any():
            raise ValueError("customer_id values must be non-empty and unique.")

    return result.reset_index(drop=True)


def read_customer_upload(filename: str, content: bytes) -> pd.DataFrame:
    """Read a CSV or XLSX upload and validate its customer-level schema."""
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit.")

    extension = Path(filename).suffix.lower()
    if extension == ".csv":
        frame = pd.read_csv(BytesIO(content))
    elif extension == ".xlsx":
        frame = pd.read_excel(BytesIO(content), engine="openpyxl")
    else:
        raise ValueError("Only .csv and .xlsx files are supported.")
    return validate_customer_dataset(frame)


class DatasetStore:
    """SQLite-backed compressed datasets with immutable versions and audit metadata."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        configured = database_path or os.getenv("ORION_DB_PATH", "data/orion_decisions.db")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS customer_datasets (
                    dataset_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    row_count INTEGER NOT NULL,
                    columns_json TEXT NOT NULL,
                    csv_gzip BLOB NOT NULL,
                    dataset_group_id TEXT,
                    version_number INTEGER,
                    content_sha256 TEXT,
                    schema_sha256 TEXT,
                    description TEXT NOT NULL DEFAULT '',
                    source_type TEXT NOT NULL DEFAULT 'upload'
                )
                """
            )
            self._migrate_dataset_columns(connection)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_customer_datasets_created ON customer_datasets(created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_customer_datasets_group ON customer_datasets(dataset_group_id, version_number)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_dataset_version "
                "ON customer_datasets(dataset_group_id, version_number)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dataset_audit_events (
                    event_id TEXT PRIMARY KEY,
                    dataset_group_id TEXT NOT NULL,
                    dataset_id TEXT,
                    action TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_dataset_audit_group ON dataset_audit_events(dataset_group_id, occurred_at)"
            )

    @staticmethod
    def _migrate_dataset_columns(connection: sqlite3.Connection) -> None:
        """Add version/provenance columns to existing SQLite libraries without losing rows."""
        existing = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(customer_datasets)").fetchall()
        }
        additions = {
            "dataset_group_id": "TEXT",
            "version_number": "INTEGER",
            "content_sha256": "TEXT",
            "schema_sha256": "TEXT",
            "description": "TEXT NOT NULL DEFAULT ''",
            "source_type": "TEXT NOT NULL DEFAULT 'upload'",
        }
        for name, declaration in additions.items():
            if name not in existing:
                connection.execute(
                    f"ALTER TABLE customer_datasets ADD COLUMN {name} {declaration}"
                )

        rows = connection.execute(
            """
            SELECT dataset_id, csv_gzip, columns_json
            FROM customer_datasets
            WHERE dataset_group_id IS NULL OR version_number IS NULL
               OR content_sha256 IS NULL OR schema_sha256 IS NULL
            """
        ).fetchall()
        for row in rows:
            schema_bytes = row["columns_json"].encode("utf-8")
            connection.execute(
                """
                UPDATE customer_datasets
                SET dataset_group_id = COALESCE(dataset_group_id, dataset_id),
                    version_number = COALESCE(version_number, 1),
                    content_sha256 = COALESCE(content_sha256, ?),
                    schema_sha256 = COALESCE(schema_sha256, ?)
                WHERE dataset_id = ?
                """,
                (
                    hashlib.sha256(row["csv_gzip"]).hexdigest(),
                    hashlib.sha256(schema_bytes).hexdigest(),
                    row["dataset_id"],
                ),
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
    def _audit(
        connection: sqlite3.Connection,
        *,
        group_id: str,
        dataset_id: str | None,
        action: str,
        details: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            INSERT INTO dataset_audit_events
                (event_id, dataset_group_id, dataset_id, action, occurred_at, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                group_id,
                dataset_id,
                action,
                datetime.now(UTC).isoformat(),
                json.dumps(details, sort_keys=True, default=str),
            ),
        )

    @staticmethod
    def _metadata(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "dataset_id": row["dataset_id"],
            "dataset_group_id": row["dataset_group_id"],
            "version_number": int(row["version_number"] or 1),
            "filename": row["filename"],
            "created_at": row["created_at"],
            "row_count": int(row["row_count"]),
            "columns": json.loads(row["columns_json"]),
            "content_sha256": row["content_sha256"],
            "schema_sha256": row["schema_sha256"],
            "description": row["description"] or "",
            "source_type": row["source_type"] or "upload",
        }

    def save_dataset(
        self,
        filename: str,
        frame: pd.DataFrame,
        *,
        dataset_group_id: str | None = None,
        description: str = "",
        source_type: str = "upload",
    ) -> dict[str, Any]:
        """Save a new immutable dataset version, optionally within an existing dataset group."""
        validated = validate_customer_dataset(frame)
        dataset_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        safe_filename = Path(filename).name[:180] or "customer-upload"
        csv_bytes = validated.to_csv(index=False).encode("utf-8")
        compressed = gzip.compress(csv_bytes, compresslevel=6)
        content_sha256 = hashlib.sha256(csv_bytes).hexdigest()
        columns = list(validated.columns)
        schema_sha256 = hashlib.sha256(
            json.dumps(columns, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        safe_description = str(description).strip()[:500]
        safe_source_type = str(source_type).strip().lower()[:40] or "upload"

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if dataset_group_id:
                group = connection.execute(
                    "SELECT dataset_group_id FROM customer_datasets WHERE dataset_group_id = ? LIMIT 1",
                    (dataset_group_id,),
                ).fetchone()
                if group is None:
                    raise ValueError("The selected dataset collection does not exist.")
                latest = connection.execute(
                    """
                    SELECT version_number, content_sha256
                    FROM customer_datasets
                    WHERE dataset_group_id = ?
                    ORDER BY version_number DESC LIMIT 1
                    """,
                    (dataset_group_id,),
                ).fetchone()
                if latest and latest["content_sha256"] == content_sha256:
                    raise ValueError("No changes detected. This dataset matches the latest saved version.")
                latest_stored_version = int(latest["version_number"]) if latest else 0
                historical_events = connection.execute(
                    """
                    SELECT details_json
                    FROM dataset_audit_events
                    WHERE dataset_group_id = ?
                      AND action IN ('dataset_created', 'version_created', 'version_deleted')
                    """,
                    (dataset_group_id,),
                ).fetchall()
                audited_versions = [
                    int(json.loads(event["details_json"]).get("version_number", 0))
                    for event in historical_events
                ]
                version_number = max([latest_stored_version, *audited_versions]) + 1
                group_id = dataset_group_id
            else:
                group_id = str(uuid4())
                version_number = 1

            connection.execute(
                """
                INSERT INTO customer_datasets (
                    dataset_id, filename, created_at, row_count, columns_json, csv_gzip,
                    dataset_group_id, version_number, content_sha256, schema_sha256,
                    description, source_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    safe_filename,
                    created_at,
                    len(validated),
                    json.dumps(columns, ensure_ascii=False),
                    compressed,
                    group_id,
                    version_number,
                    content_sha256,
                    schema_sha256,
                    safe_description,
                    safe_source_type,
                ),
            )
            self._audit(
                connection,
                group_id=group_id,
                dataset_id=dataset_id,
                action="version_created" if version_number > 1 else "dataset_created",
                details={
                    "filename": safe_filename,
                    "version_number": version_number,
                    "row_count": len(validated),
                    "column_count": len(columns),
                    "content_sha256": content_sha256,
                    "schema_sha256": schema_sha256,
                    "source_type": safe_source_type,
                },
            )

        return {
            "dataset_id": dataset_id,
            "dataset_group_id": group_id,
            "version_number": version_number,
            "filename": safe_filename,
            "created_at": created_at,
            "row_count": int(len(validated)),
            "columns": columns,
            "content_sha256": content_sha256,
            "schema_sha256": schema_sha256,
            "description": safe_description,
            "source_type": safe_source_type,
        }

    def list_datasets(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM customer_datasets
                ORDER BY created_at DESC, version_number DESC LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [self._metadata(row) for row in rows]

    def list_dataset_groups(self, limit: int = 100) -> list[dict[str, Any]]:
        """List logical datasets with their latest version and version count."""
        safe_limit = max(1, min(int(limit), 200))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    latest.dataset_group_id,
                    latest.dataset_id,
                    latest.filename,
                    latest.created_at,
                    latest.row_count,
                    latest.columns_json,
                    latest.version_number,
                    latest.content_sha256,
                    latest.schema_sha256,
                    latest.description,
                    latest.source_type,
                    grouped.version_count
                FROM customer_datasets AS latest
                JOIN (
                    SELECT dataset_group_id, MAX(version_number) AS max_version,
                           COUNT(*) AS version_count
                    FROM customer_datasets
                    GROUP BY dataset_group_id
                ) AS grouped
                  ON grouped.dataset_group_id = latest.dataset_group_id
                 AND grouped.max_version = latest.version_number
                ORDER BY latest.created_at DESC LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [
            {
                **self._metadata(row),
                "version_count": int(row["version_count"]),
            }
            for row in rows
        ]

    def list_dataset_versions(self, dataset_group_id: str) -> list[dict[str, Any]]:
        """List all immutable versions of one logical dataset."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM customer_datasets
                WHERE dataset_group_id = ?
                ORDER BY version_number DESC
                """,
                (dataset_group_id,),
            ).fetchall()
        return [self._metadata(row) for row in rows]

    def list_audit_events(
        self, dataset_group_id: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        query = """
            SELECT event_id, dataset_group_id, dataset_id, action, occurred_at, details_json
            FROM dataset_audit_events
        """
        parameters: list[Any] = []
        if dataset_group_id:
            query += " WHERE dataset_group_id = ?"
            parameters.append(dataset_group_id)
        query += " ORDER BY occurred_at DESC LIMIT ?"
        parameters.append(safe_limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "dataset_group_id": row["dataset_group_id"],
                "dataset_id": row["dataset_id"],
                "action": row["action"],
                "occurred_at": row["occurred_at"],
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]

    def get_dataset(self, dataset_id: str) -> tuple[dict[str, Any], pd.DataFrame] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM customer_datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
        if row is None:
            return None
        metadata = self._metadata(row)
        csv_bytes = gzip.decompress(row["csv_gzip"])
        frame = pd.read_csv(BytesIO(csv_bytes))
        return metadata, frame

    def delete_dataset(self, dataset_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT dataset_group_id, filename, version_number FROM customer_datasets WHERE dataset_id = ?",
                (dataset_id,),
            ).fetchone()
            if row is None:
                return False
            self._audit(
                connection,
                group_id=row["dataset_group_id"],
                dataset_id=dataset_id,
                action="version_deleted",
                details={
                    "filename": row["filename"],
                    "version_number": row["version_number"],
                },
            )
            cursor = connection.execute(
                "DELETE FROM customer_datasets WHERE dataset_id = ?", (dataset_id,)
            )
        return cursor.rowcount > 0
