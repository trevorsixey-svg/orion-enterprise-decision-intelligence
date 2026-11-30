"""Validated, persistent customer-dataset ingestion for ORION AI."""

import gzip
import json
import os
import sqlite3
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
        if column in result.columns:
            if not set(result[column].unique()).issubset({0, 1}):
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
    """SQLite-backed compressed storage for validated customer datasets."""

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
                    csv_gzip BLOB NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_customer_datasets_created ON customer_datasets(created_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        return connection

    def save_dataset(self, filename: str, frame: pd.DataFrame) -> dict[str, Any]:
        dataset_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        csv_bytes = frame.to_csv(index=False).encode("utf-8")
        compressed = gzip.compress(csv_bytes, compresslevel=6)
        columns = list(frame.columns)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO customer_datasets
                    (dataset_id, filename, created_at, row_count, columns_json, csv_gzip)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (dataset_id, Path(filename).name[:180], created_at, len(frame), json.dumps(columns), compressed),
            )
        return {
            "dataset_id": dataset_id,
            "filename": Path(filename).name[:180],
            "created_at": created_at,
            "row_count": int(len(frame)),
            "columns": columns,
        }

    def list_datasets(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT dataset_id, filename, created_at, row_count, columns_json
                FROM customer_datasets ORDER BY created_at DESC LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [
            {
                "dataset_id": row["dataset_id"],
                "filename": row["filename"],
                "created_at": row["created_at"],
                "row_count": int(row["row_count"]),
                "columns": json.loads(row["columns_json"]),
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
        metadata = {
            "dataset_id": row["dataset_id"],
            "filename": row["filename"],
            "created_at": row["created_at"],
            "row_count": int(row["row_count"]),
            "columns": json.loads(row["columns_json"]),
        }
        csv_bytes = gzip.decompress(row["csv_gzip"])
        frame = pd.read_csv(BytesIO(csv_bytes))
        return metadata, frame

    def delete_dataset(self, dataset_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM customer_datasets WHERE dataset_id = ?", (dataset_id,)
            )
        return cursor.rowcount > 0
