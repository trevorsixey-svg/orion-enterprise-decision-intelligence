from io import BytesIO

import pandas as pd
import pytest

from orion.data import generate_enterprise_data
from orion.datasets import DatasetStore, read_customer_upload, validate_customer_dataset
from orion.predictive import compare_churn_models


def test_customer_dataset_validation_adds_unique_customer_ids():
    frame = generate_enterprise_data(n=500, seed=19).drop(columns=["customer_id"])
    validated = validate_customer_dataset(frame)
    assert validated["customer_id"].is_unique
    assert validated["customer_id"].iloc[0] == "UPLOAD-000001"
    assert len(validated) == 500


def test_customer_dataset_validation_rejects_missing_required_column():
    frame = generate_enterprise_data(n=500, seed=20).drop(columns=["engagement_score"])
    with pytest.raises(ValueError, match="engagement_score"):
        validate_customer_dataset(frame)


def test_customer_dataset_validation_rejects_invalid_churn_values():
    frame = generate_enterprise_data(n=500, seed=21)
    frame.loc[0, "churn"] = 2
    with pytest.raises(ValueError, match="binary classes"):
        validate_customer_dataset(frame)


def test_csv_upload_is_parsed_and_validated():
    frame = generate_enterprise_data(n=500, seed=22)
    uploaded = read_customer_upload("customers.csv", frame.to_csv(index=False).encode("utf-8"))
    assert len(uploaded) == 500
    assert uploaded["customer_id"].is_unique


def test_xlsx_upload_is_parsed_and_validated():
    frame = generate_enterprise_data(n=500, seed=25)
    buffer = BytesIO()
    frame.to_excel(buffer, index=False, engine="openpyxl")
    uploaded = read_customer_upload("customers.xlsx", buffer.getvalue())
    assert len(uploaded) == 500
    assert uploaded["customer_id"].is_unique


def test_dataset_store_persists_and_deletes_dataset(tmp_path):
    store = DatasetStore(tmp_path / "datasets.sqlite")
    frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=23))
    metadata = store.save_dataset("customers.csv", frame)
    assert metadata["row_count"] == 400
    listed = store.list_datasets()
    assert listed[0]["dataset_id"] == metadata["dataset_id"]
    loaded_metadata, loaded_frame = store.get_dataset(metadata["dataset_id"])
    assert loaded_metadata["filename"] == "customers.csv"
    pd.testing.assert_frame_equal(loaded_frame, frame, check_dtype=False)
    assert store.delete_dataset(metadata["dataset_id"]) is True
    assert store.get_dataset(metadata["dataset_id"]) is None


def test_model_comparison_returns_three_models_and_customer_level_risk():
    frame = validate_customer_dataset(generate_enterprise_data(n=700, seed=24))
    result = compare_churn_models(frame, seed=24)
    assert len(result["models"]) == 3
    assert result["best_model"] in {
        "Logistic Regression",
        "Random Forest",
        "Gradient Boosting",
    }
    assert 0 <= result["best_metrics"]["roc_auc"] <= 1
    assert len(result["predictions"]) == result["holdout_rows"]
    assert result["predictions"]["customer_id"].notna().all()



def test_dataset_store_tracks_immutable_versions_and_provenance(tmp_path):
    store = DatasetStore(tmp_path / "versioned.sqlite")
    first_frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=81))
    first = store.save_dataset(
        "customers.csv",
        first_frame,
        description="Initial customer cohort",
        source_type="uploaded_csv",
    )

    changed_frame = first_frame.copy()
    changed_frame["monthly_spend"] = changed_frame["monthly_spend"] * 1.05
    second = store.save_dataset(
        "customers.csv",
        changed_frame,
        dataset_group_id=first["dataset_group_id"],
        description="Updated spend values",
        source_type="uploaded_csv",
    )

    assert first["version_number"] == 1
    assert second["version_number"] == 2
    assert first["dataset_group_id"] == second["dataset_group_id"]
    assert first["content_sha256"] != second["content_sha256"]
    assert first["schema_sha256"] == second["schema_sha256"]

    versions = store.list_dataset_versions(first["dataset_group_id"])
    assert [item["version_number"] for item in versions] == [2, 1]
    assert versions[0]["description"] == "Updated spend values"

    groups = store.list_dataset_groups()
    assert len(groups) == 1
    assert groups[0]["version_count"] == 2
    assert groups[0]["dataset_id"] == second["dataset_id"]

    metadata, restored = store.get_dataset(first["dataset_id"])
    assert metadata["version_number"] == 1
    pd.testing.assert_frame_equal(restored, first_frame, check_dtype=False)


def test_dataset_store_rejects_duplicate_content_as_new_version(tmp_path):
    store = DatasetStore(tmp_path / "no-duplicate-version.sqlite")
    frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=82))
    first = store.save_dataset("cohort.csv", frame)
    with pytest.raises(ValueError, match="No changes detected"):
        store.save_dataset(
            "cohort.csv",
            frame,
            dataset_group_id=first["dataset_group_id"],
        )
    assert len(store.list_dataset_versions(first["dataset_group_id"])) == 1


def test_dataset_store_audits_create_version_and_delete_events(tmp_path):
    store = DatasetStore(tmp_path / "audit.sqlite")
    frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=83))
    first = store.save_dataset("cohort.csv", frame)
    changed = frame.copy()
    changed["monthly_spend"] = changed["monthly_spend"] + 1
    second = store.save_dataset(
        "cohort.csv",
        changed,
        dataset_group_id=first["dataset_group_id"],
    )
    assert store.delete_dataset(second["dataset_id"])
    events = store.list_audit_events(first["dataset_group_id"])
    assert [event["action"] for event in events] == [
        "version_deleted",
        "version_created",
        "dataset_created",
    ]
    assert events[0]["details"]["version_number"] == 2


def test_dataset_store_migrates_legacy_dataset_table_without_losing_rows(tmp_path):
    import gzip
    import json
    import sqlite3
    from datetime import UTC, datetime

    database = tmp_path / "legacy.sqlite"
    frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=84))
    compressed = gzip.compress(frame.to_csv(index=False).encode("utf-8"))
    connection = sqlite3.connect(database)
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE customer_datasets (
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
                """
                INSERT INTO customer_datasets
                    (dataset_id, filename, created_at, row_count, columns_json, csv_gzip)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "legacy-id",
                    "legacy.csv",
                    datetime.now(UTC).isoformat(),
                    len(frame),
                    json.dumps(list(frame.columns)),
                    compressed,
                ),
            )
    finally:
        connection.close()

    store = DatasetStore(database)
    metadata, restored = store.get_dataset("legacy-id")
    assert metadata["dataset_group_id"] == "legacy-id"
    assert metadata["version_number"] == 1
    assert metadata["content_sha256"]
    assert metadata["schema_sha256"]
    pd.testing.assert_frame_equal(restored, frame, check_dtype=False)



def test_dataset_version_numbers_are_not_reused_after_latest_version_deletion(tmp_path):
    store = DatasetStore(tmp_path / "version-gap.sqlite")
    frame = validate_customer_dataset(generate_enterprise_data(n=400, seed=85))
    first = store.save_dataset("cohort.csv", frame)
    changed = frame.copy()
    changed["monthly_spend"] = changed["monthly_spend"] + 2
    second = store.save_dataset(
        "cohort.csv",
        changed,
        dataset_group_id=first["dataset_group_id"],
    )
    assert store.delete_dataset(second["dataset_id"])

    third_frame = frame.copy()
    third_frame["monthly_spend"] = third_frame["monthly_spend"] + 3
    third = store.save_dataset(
        "cohort.csv",
        third_frame,
        dataset_group_id=first["dataset_group_id"],
    )
    assert third["version_number"] == 3
