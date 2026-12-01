from io import BytesIO

from fastapi.testclient import TestClient

import orion.api as api_module
from orion.data import generate_enterprise_data
from orion.datasets import DatasetStore
from orion.storage import DecisionStore


def test_health_and_overview_endpoints():
    client = TestClient(api_module.app)
    assert client.get("/health").json()["status"] == "ok"
    overview = client.get("/overview").json()
    assert overview["customer_records"] == 4000
    assert 0 < overview["churn_rate"] < 1
    assert overview["data_source"] == "seeded_synthetic"


def test_scenario_and_optimisation_api_persist_runs(tmp_path):
    api_module.store = DecisionStore(tmp_path / "api.sqlite")
    client = TestClient(api_module.app)
    scenario = client.post("/scenario", json={"months": 6, "simulations": 600})
    assert scenario.status_code == 200
    scenario_body = scenario.json()
    assert scenario_body["run_id"]
    assert len(scenario_body["summary"]) == 6

    optimisation = client.post("/optimise", json={"budget": 100000})
    assert optimisation.status_code == 200
    assert optimisation.json()["allocated"] <= 100000 + 1e-6
    assert client.get("/runs").status_code == 200
    assert client.get(f"/runs/{scenario_body['run_id']}").status_code == 200
    scenario_runs = client.get("/runs?run_type=scenario").json()
    assert scenario_runs
    assert all(item["run_type"] == "scenario" for item in scenario_runs)
    searched_runs = client.get("/runs?search=budget allocation").json()
    assert any("Budget allocation" in item["title"] for item in searched_runs)
    assert client.get("/runs?run_type=not-a-run-type").json() == []


def test_api_rejects_invalid_scenario_inputs():
    client = TestClient(api_module.app)
    response = client.post("/scenario", json={"gross_margin": 1.5})
    assert response.status_code == 422


def test_bayesian_endpoint_returns_posterior_comparison():
    response = TestClient(api_module.app).post(
        "/bayesian",
        json={
            "conversions_a": 510,
            "trials_a": 5000,
            "conversions_b": 565,
            "trials_b": 5000,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["probability_b_better"] <= 1
    assert body["difference_ci_lower"] < body["difference_ci_upper"]


def test_bayesian_endpoint_rejects_invalid_conversion_counts():
    response = TestClient(api_module.app).post(
        "/bayesian",
        json={
            "conversions_a": 600,
            "trials_a": 500,
            "conversions_b": 50,
            "trials_b": 500,
        },
    )
    assert response.status_code == 422


def test_forecast_endpoint_accepts_configurable_horizon():
    response = TestClient(api_module.app).get("/forecast?horizon=6")
    assert response.status_code == 200
    assert response.json()["horizon"] == 6
    assert len(response.json()["forecast"]) == 6


def test_scenario_comparison_and_custom_optimisation():
    client = TestClient(api_module.app)
    comparison = client.post(
        "/scenario/compare",
        json={
            "scenarios": [
                {"name": "Downside", "monthly_growth_rate": -0.01, "months": 6, "simulations": 600},
                {"name": "Base case", "monthly_growth_rate": 0.01, "months": 6, "simulations": 600},
                {"name": "Upside", "monthly_growth_rate": 0.025, "months": 6, "simulations": 600},
            ]
        },
    )
    assert comparison.status_code == 200
    assert len(comparison.json()["scenarios"]) == 3
    assert comparison.json()["run_id"]

    optimisation = client.post(
        "/optimise",
        json={
            "budget": 100000,
            "channels": [
                {"channel": "Search", "marginal_return": 2.5, "min_share": 0.2, "max_share": 0.6},
                {"channel": "Lifecycle", "marginal_return": 1.8, "min_share": 0.2, "max_share": 0.8},
            ],
        },
    )
    assert optimisation.status_code == 200
    assert len(optimisation.json()["allocation"]) == 2


def test_dataset_upload_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ORION_ALLOW_DATA_UPLOAD", raising=False)
    response = TestClient(api_module.app).post(
        "/datasets/upload",
        files={"file": ("customers.csv", b"age,tenure_months", "text/csv")},
    )
    assert response.status_code == 403


def test_dataset_upload_preview_model_comparison_and_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("ORION_ALLOW_DATA_UPLOAD", "true")
    api_module.dataset_store = DatasetStore(tmp_path / "uploads.sqlite")
    api_module.store = DecisionStore(tmp_path / "runs.sqlite")
    frame = generate_enterprise_data(n=420, seed=31)
    csv_bytes = frame.to_csv(index=False).encode("utf-8")
    client = TestClient(api_module.app)

    uploaded = client.post(
        "/datasets/upload",
        files={"file": ("orion_customers.csv", BytesIO(csv_bytes), "text/csv")},
    )
    assert uploaded.status_code == 200
    metadata = uploaded.json()
    dataset_id = metadata["dataset_id"]
    assert metadata["row_count"] == 420

    preview = client.get(f"/datasets/{dataset_id}/preview?limit=7")
    assert preview.status_code == 200
    assert len(preview.json()["preview"]) == 7

    overview = client.get(f"/datasets/{dataset_id}/overview")
    assert overview.status_code == 200
    assert overview.json()["causal_ready"] is True
    quality = overview.json()["data_quality"]
    assert quality["rows"] == 420
    assert quality["columns"] == len(frame.columns) + (0 if "customer_id" in frame.columns else 1)
    assert quality["duplicate_customer_ids"] == 0
    assert quality["missing_values_imputed"] is False
    assert quality["outliers_removed"] is False
    assert {item["class"] for item in quality["churn_distribution"]} == {"Retained", "Churned"}
    assert "monthly_spend" in {item["column"] for item in quality["numeric_summary"]}

    comparison = client.post(f"/datasets/{dataset_id}/model-comparison")
    assert comparison.status_code == 200
    assert len(comparison.json()["models"]) == 3
    assert comparison.json()["predictions"]

    causal = client.get(f"/datasets/{dataset_id}/causal")
    assert causal.status_code == 200
    assert "pseudo_outcomes" not in causal.json()

    deleted = client.delete(f"/datasets/{dataset_id}")
    assert deleted.status_code == 200
    assert client.get(f"/datasets/{dataset_id}/preview").status_code == 404
