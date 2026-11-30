"""FastAPI service exposing ORION analytical modules."""

from functools import lru_cache

from fastapi import FastAPI, HTTPException

from orion.bayesian import compare_conversion_rates
from orion.causal import estimate_treatment_effect
from orion.data import generate_enterprise_data, generate_monthly_revenue
from orion.forecasting import forecast_revenue
from orion.optimisation import optimise_budget
from orion.predictive import evaluate_churn_model
from orion.scenarios import simulate_scenario
from orion.schemas import BayesianRequest, OptimisationRequest, ScenarioRequest
from orion.storage import DecisionStore

app = FastAPI(
    title="ORION AI Decision Intelligence API",
    version="1.0.0",
    description="Predictive, causal, Bayesian, forecasting, scenario and optimisation endpoints.",
)
store = DecisionStore()


@lru_cache(maxsize=1)
def _enterprise_data():
    return generate_enterprise_data(n=4000, seed=42)


@lru_cache(maxsize=1)
def _revenue_data():
    return generate_monthly_revenue(periods=72, seed=42)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "orion-ai", "version": "1.0.0"}


@app.get("/overview")
def overview() -> dict:
    data = _enterprise_data()
    revenue = _revenue_data()
    return {
        "customer_records": int(len(data)),
        "average_monthly_spend": float(data["monthly_spend"].mean()),
        "average_12m_profit": float(data["profit_12m"].mean()),
        "churn_rate": float(data["churn"].mean()),
        "campaign_treatment_rate": float(data["campaign_treatment"].mean()),
        "latest_monthly_revenue": float(revenue["revenue"].iloc[-1]),
    }


@app.get("/predictive")
def predictive() -> dict:
    result = evaluate_churn_model(_enterprise_data())
    return {
        "metrics": result["metrics"],
        "feature_importance": result["feature_importance"].to_dict(orient="records"),
        "confusion_matrix": result["confusion_matrix"],
    }


@app.get("/causal")
def causal() -> dict:
    result = estimate_treatment_effect(_enterprise_data())
    return {key: value for key, value in result.items() if key != "pseudo_outcomes"}


@app.get("/forecast")
def forecast(horizon: int = 12) -> dict:
    try:
        result = forecast_revenue(_revenue_data(), horizon=horizon)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "metrics": result["metrics"],
        "forecast": result["forecast"].to_dict(orient="records"),
        "validation": result["validation"].to_dict(orient="records"),
    }


@app.post("/scenario")
def scenario(request: ScenarioRequest) -> dict:
    result = simulate_scenario(**request.model_dump())
    run_id = store.save_run(
        "scenario",
        f"{request.months}-month scenario simulation",
        {"assumptions": result["assumptions"], "totals": result["totals"]},
    )
    return {
        "run_id": run_id,
        "totals": result["totals"],
        "summary": result["summary"].to_dict(orient="records"),
        "assumptions": result["assumptions"],
    }


@app.post("/optimise")
def optimise(request: OptimisationRequest) -> dict:
    result = optimise_budget(budget=request.budget)
    run_id = store.save_run(
        "optimisation",
        f"Budget allocation: {request.budget:,.0f}",
        {
            "budget": result["budget"],
            "allocated": result["allocated"],
            "expected_contribution": result["expected_contribution"],
            "allocation": result["allocation"].to_dict(orient="records"),
        },
    )
    return {
        "run_id": run_id,
        "budget": result["budget"],
        "allocated": result["allocated"],
        "unallocated": result["unallocated"],
        "expected_contribution": result["expected_contribution"],
        "expected_net_contribution": result["expected_net_contribution"],
        "allocation": result["allocation"].to_dict(orient="records"),
    }


@app.get("/runs")
def list_runs(limit: int = 50) -> list[dict]:
    return store.list_runs(limit)


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Decision run not found.")
    return result


@app.post("/bayesian")
def bayesian(request: BayesianRequest) -> dict:
    try:
        return compare_conversion_rates(
            conversions_a=request.conversions_a,
            trials_a=request.trials_a,
            conversions_b=request.conversions_b,
            trials_b=request.trials_b,
            prior_alpha=request.prior_alpha,
            prior_beta=request.prior_beta,
            draws=request.draws,
            seed=request.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
