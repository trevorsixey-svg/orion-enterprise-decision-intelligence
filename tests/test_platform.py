import numpy as np
import pandas as pd
import pytest

from orion.bayesian import compare_conversion_rates
from orion.causal import estimate_treatment_effect
from orion.data import generate_enterprise_data, generate_monthly_revenue
from orion.forecasting import forecast_revenue
from orion.optimisation import optimise_budget
from orion.predictive import evaluate_churn_model
from orion.scenarios import simulate_scenario
from orion.storage import DecisionStore


def test_enterprise_data_is_reproducible_and_contains_simulation_truth():
    first = generate_enterprise_data(n=800, seed=7)
    second = generate_enterprise_data(n=800, seed=7)
    pd.testing.assert_frame_equal(first, second)
    assert first.attrs["simulation_truth"]["true_ate"] > 0
    assert "true_treatment_effect" not in first.columns
    assert set(first["churn"].unique()) == {0, 1}


def test_enterprise_generator_rejects_small_sample():
    with pytest.raises(ValueError):
        generate_enterprise_data(n=100)


def test_monthly_revenue_generator_returns_month_start_series():
    frame = generate_monthly_revenue(periods=48, seed=3)
    assert len(frame) == 48
    assert frame["date"].is_monotonic_increasing
    assert (frame["revenue"] > 0).all()


def test_predictive_model_returns_bounded_holdout_metrics():
    result = evaluate_churn_model(generate_enterprise_data(n=1000, seed=8))
    assert 0 <= result["metrics"]["roc_auc"] <= 1
    assert 0 <= result["metrics"]["average_precision"] <= 1
    assert len(result["feature_importance"]) == 7
    assert len(result["confusion_matrix"]) == 2


def test_causal_aipw_recovers_simulated_effect_within_tolerance():
    data = generate_enterprise_data(n=2400, seed=12)
    truth = data.attrs["simulation_truth"]["true_ate"]
    result = estimate_treatment_effect(data, bootstrap_draws=250, seed=12)
    assert abs(result["estimate"] - truth) < 24
    assert result["ci_lower"] < result["ci_upper"]
    assert result["max_abs_smd_before"] >= 0
    assert result["max_abs_smd_after_ipw"] >= 0
    assert len(result["pseudo_outcomes"]) == len(data)


def test_causal_estimator_rejects_missing_treatment_group():
    data = generate_enterprise_data(n=500, seed=1)
    data["campaign_treatment"] = 1
    with pytest.raises(ValueError):
        estimate_treatment_effect(data, bootstrap_draws=100)


def test_forecast_produces_positive_future_values_and_holdout_metrics():
    result = forecast_revenue(generate_monthly_revenue(periods=60, seed=11), horizon=9)
    assert len(result["forecast"]) == 9
    assert (result["forecast"]["forecast"] > 0).all()
    assert result["metrics"]["holdout_months"] == 12
    assert result["metrics"]["holdout_mae"] >= 0


def test_forecast_rejects_short_horizon():
    with pytest.raises(ValueError):
        forecast_revenue(generate_monthly_revenue(periods=60), horizon=30)


def test_bayesian_comparison_is_deterministic_and_probabilities_are_bounded():
    first = compare_conversion_rates(500, 5000, 570, 5000, seed=10)
    second = compare_conversion_rates(500, 5000, 570, 5000, seed=10)
    assert first == second
    assert 0 <= first["probability_b_better"] <= 1
    assert first["difference_ci_lower"] < first["difference_ci_upper"]
    assert first["posterior_mean_b"] > first["posterior_mean_a"]


def test_bayesian_comparison_rejects_invalid_counts():
    with pytest.raises(ValueError):
        compare_conversion_rates(600, 500, 100, 500)


def test_scenario_simulation_is_reproducible_and_quantiles_ordered():
    first = simulate_scenario(simulations=800, months=6, seed=15)
    second = simulate_scenario(simulations=800, months=6, seed=15)
    pd.testing.assert_frame_equal(first["summary"], second["summary"])
    assert (first["summary"]["revenue_p10"] <= first["summary"]["revenue_median"]).all()
    assert (first["summary"]["revenue_median"] <= first["summary"]["revenue_p90"]).all()
    assert 0 <= first["totals"]["probability_positive_profit"] <= 1


def test_scenario_rejects_invalid_margin():
    with pytest.raises(ValueError):
        simulate_scenario(gross_margin=0.95)


def test_budget_optimisation_respects_total_budget_and_bounds():
    result = optimise_budget(250_000)
    allocation = result["allocation"]
    assert result["allocated"] <= 250_000 + 1e-6
    assert result["allocated"] > 0
    assert np.isclose(allocation["allocation"].sum(), result["allocated"])
    assert (allocation["budget_share"] >= 0).all()
    assert (allocation["budget_share"] <= 1).all()


def test_budget_optimisation_rejects_nonpositive_budget():
    with pytest.raises(ValueError):
        optimise_budget(0)


def test_decision_store_persists_and_retrieves_runs(tmp_path):
    store = DecisionStore(tmp_path / "orion.sqlite")
    run_id = store.save_run("scenario", "Test scenario", {"profit": 1234.5})
    assert store.get_run(run_id)["payload"]["profit"] == 1234.5
    assert store.list_runs(limit=5)[0]["run_id"] == run_id
    assert store.list_runs(limit=5, run_type="scenario")[0]["run_id"] == run_id
    assert store.list_runs(limit=5, run_type="optimisation") == []
    assert store.list_runs(limit=5, search="TEST SCENARIO")[0]["run_id"] == run_id
    assert store.list_runs(limit=5, search="not-present") == []
    assert store.get_run("missing") is None
