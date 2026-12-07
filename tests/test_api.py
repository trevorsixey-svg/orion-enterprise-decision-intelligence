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
    dataset_group_id = metadata["dataset_group_id"]
    assert metadata["row_count"] == 420
    assert metadata["version_number"] == 1
    assert metadata["content_sha256"]
    assert metadata["schema_sha256"]

    groups = client.get("/datasets/groups").json()
    assert len(groups) == 1
    assert groups[0]["version_count"] == 1
    first_versions = client.get(f"/datasets/groups/{dataset_group_id}/versions").json()
    assert len(first_versions) == 1
    assert first_versions[0]["version_number"] == 1

    changed_frame = frame.copy()
    changed_frame["monthly_spend"] = changed_frame["monthly_spend"] * 1.02
    second_upload = client.post(
        "/datasets/upload",
        data={
            "dataset_group_id": dataset_group_id,
            "description": "Monthly refresh",
        },
        files={
            "file": (
                "orion_customers.csv",
                BytesIO(changed_frame.to_csv(index=False).encode("utf-8")),
                "text/csv",
            )
        },
    )
    assert second_upload.status_code == 200
    second_metadata = second_upload.json()
    assert second_metadata["version_number"] == 2
    assert second_metadata["content_sha256"] != metadata["content_sha256"]
    version_history = client.get(
        f"/datasets/groups/{dataset_group_id}/versions"
    ).json()
    assert [item["version_number"] for item in version_history] == [2, 1]
    audit_history = client.get(
        f"/datasets/groups/{dataset_group_id}/audit"
    ).json()
    assert [item["action"] for item in audit_history] == ["version_created", "dataset_created"]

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



def test_executive_customer_segments_are_complete_and_descriptive():
    response = TestClient(api_module.app).get("/segments")
    assert response.status_code == 200
    body = response.json()
    assert body["data_source"] == "seeded_synthetic"
    assert sum(item["customers"] for item in body["tenure_segments"]) == 4000
    assert sum(item["customers"] for item in body["spend_segments"]) == 4000
    assert all(0 <= item["churn_rate"] <= 1 for item in body["tenure_segments"])
    assert all(item["average_monthly_spend"] > 0 for item in body["spend_segments"])


def test_decision_archive_html_and_excel_exports(tmp_path):
    api_module.store = DecisionStore(tmp_path / "archive-reports.sqlite")
    client = TestClient(api_module.app)
    scenario = client.post("/scenario", json={"months": 6, "simulations": 600})
    assert scenario.status_code == 200
    run_id = scenario.json()["run_id"]

    workbook = client.post("/reports/decision-archive.xlsx", json={"run_ids": [run_id]})
    assert workbook.status_code == 200
    assert workbook.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert workbook.content[:2] == b"PK"

    html = client.post("/reports/decision-archive.html", json={"run_ids": [run_id]})
    assert html.status_code == 200
    assert "Decision archive report" in html.text
    assert "No raw customer records included" in html.text

    invalid = client.post("/reports/decision-archive.xlsx", json={"run_ids": []})
    assert invalid.status_code == 422


def test_dataset_executive_reports_are_summary_only(tmp_path, monkeypatch):
    from openpyxl import load_workbook

    monkeypatch.setenv("ORION_ALLOW_DATA_UPLOAD", "true")
    api_module.dataset_store = DatasetStore(tmp_path / "report-datasets.sqlite")
    api_module.store = DecisionStore(tmp_path / "report-runs.sqlite")
    frame = generate_enterprise_data(n=420, seed=61).drop(columns=["profit_12m"])
    client = TestClient(api_module.app)
    uploaded = client.post(
        "/datasets/upload",
        files={
            "file": (
                "executive-cohort.csv",
                BytesIO(frame.to_csv(index=False).encode("utf-8")),
                "text/csv",
            )
        },
    )
    assert uploaded.status_code == 200
    dataset_id = uploaded.json()["dataset_id"]

    workbook_response = client.get(
        f"/reports/datasets/{dataset_id}/executive.xlsx"
    )
    assert workbook_response.status_code == 200
    workbook = load_workbook(BytesIO(workbook_response.content), read_only=True)
    assert "Executive Summary" in workbook.sheetnames
    assert "Data Quality" in workbook.sheetnames
    assert "Model Benchmark" in workbook.sheetnames
    assert "Customer Data" not in workbook.sheetnames
    workbook.close()

    html_response = client.get(
        f"/reports/datasets/{dataset_id}/executive.html"
    )
    assert html_response.status_code == 200
    assert "Executive analytics report" in html_response.text
    assert "No raw customer records included" in html_response.text



def test_api_returns_expected_validation_and_not_found_responses(tmp_path):
    api_module.store = DecisionStore(tmp_path / "api-validation.sqlite")
    api_module.dataset_store = DatasetStore(tmp_path / "api-validation.sqlite")
    api_module.governance_store = __import__(
        "orion.governance", fromlist=["GovernanceStore"]
    ).GovernanceStore(tmp_path / "api-validation.sqlite")
    client = TestClient(api_module.app)

    assert client.get("/forecast?horizon=0").status_code == 422
    assert client.get("/runs/unknown-run").status_code == 404
    assert client.get("/datasets/unknown-dataset/preview").status_code == 404
    assert client.get("/governance?status=unknown").status_code == 422
    assert client.get("/governance/unknown-record/events").status_code == 404
    assert client.get("/datasets/groups/unknown-group/versions").status_code == 404


def test_dataset_upload_rejects_unsupported_file_type(monkeypatch):
    monkeypatch.setenv("ORION_ALLOW_DATA_UPLOAD", "true")
    response = TestClient(api_module.app).post(
        "/datasets/upload",
        files={"file": ("customers.txt", b"not a supported data file", "text/plain")},
    )
    assert response.status_code == 422
