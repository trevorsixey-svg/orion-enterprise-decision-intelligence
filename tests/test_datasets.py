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
