from fastapi.testclient import TestClient

import orion.api as api_module
from orion.storage import DecisionStore


def test_health_and_overview_endpoints():
    client = TestClient(api_module.app)
    assert client.get("/health").json()["status"] == "ok"
    overview = client.get("/overview").json()
    assert overview["customer_records"] == 4000
    assert 0 < overview["churn_rate"] < 1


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
