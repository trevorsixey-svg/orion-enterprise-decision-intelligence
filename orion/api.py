"""FastAPI service exposing ORION analytical and dataset workflows."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response

from orion.bayesian import compare_conversion_rates
from orion.causal import COVARIATES, estimate_treatment_effect
from orion.data import generate_enterprise_data, generate_monthly_revenue
from orion.datasets import DatasetStore, read_customer_upload
from orion.forecasting import forecast_revenue
from orion.governance import GovernanceStore
from orion.optimisation import optimise_budget
from orion.predictive import compare_churn_models, evaluate_churn_model
from orion.reporting import (
    build_analysis_workbook,
    build_decision_archive_html_report,
    build_decision_archive_workbook,
    build_executive_html_report,
)
from orion.scenarios import simulate_scenario
from orion.schemas import (
    BayesianRequest,
    OptimisationRequest,
    ScenarioComparisonRequest,
    ScenarioRequest,
)
from orion.storage import DecisionStore

load_dotenv()

app = FastAPI(
    title="ORION AI Decision Intelligence API",
    version="1.1.0",
    description=(
        "Predictive, causal, Bayesian, forecasting, scenario, optimisation "
        "and validated customer-dataset workflows."
    ),
)
store = DecisionStore()
dataset_store = DatasetStore()
governance_store = GovernanceStore()


@lru_cache(maxsize=1)
def _enterprise_data():
    return generate_enterprise_data(n=4000, seed=42)


@lru_cache(maxsize=1)
def _revenue_data():
    return generate_monthly_revenue(periods=72, seed=42)


def _load_dataset(dataset_id: str):
    result = dataset_store.get_dataset(dataset_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return result


def _upload_enabled() -> bool:
    return os.getenv("ORION_ALLOW_DATA_UPLOAD", "false").strip().lower() in {
        "1",
        "true",
        "yes",
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "orion-ai", "version": "1.1.0"}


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
        "data_source": "seeded_synthetic",
    }


def _quartile_segment_summary(data, column: str, label: str) -> list[dict]:
    """Summarise customer outcomes across reproducible value/tenure quartiles."""
    segment_codes = pd.qcut(data[column].astype(float), q=4, labels=False, duplicates="drop")
    frame = data.assign(segment=segment_codes)
    rows = []
    for code, group in frame.groupby("segment", observed=True):
        if pd.isna(code):
            continue
        rows.append(
            {
                "segment": f"{label} Q{int(code) + 1}",
                "customers": int(len(group)),
                "churn_rate": float(group["churn"].mean()),
                "average_monthly_spend": float(group["monthly_spend"].mean()),
                "average_12m_profit": float(group["profit_12m"].mean()),
                "average_tenure_months": float(group["tenure_months"].mean()),
            }
        )
    return rows


@app.get("/segments")
def customer_segments() -> dict:
    """Return descriptive customer cohort summaries for the executive dashboard."""
    data = _enterprise_data()
    return {
        "tenure_segments": _quartile_segment_summary(data, "tenure_months", "Tenure"),
        "spend_segments": _quartile_segment_summary(data, "monthly_spend", "Spend"),
        "data_source": "seeded_synthetic",
        "method": "Within-cohort quartiles; descriptive summaries, not causal effects.",
    }


@app.get("/predictive")
def predictive() -> dict:
    result = evaluate_churn_model(_enterprise_data())
    return {
        "metrics": result["metrics"],
        "feature_importance": result["feature_importance"].to_dict(orient="records"),
        "confusion_matrix": result["confusion_matrix"],
        "data_source": "seeded_synthetic",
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
        "horizon": horizon,
        "data_source": "seeded_synthetic",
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


@app.post("/scenario/compare")
def compare_scenarios(request: ScenarioComparisonRequest) -> dict:
    comparisons = []
    for variant in request.scenarios:
        parameters = variant.model_dump(exclude={"name"})
        result = simulate_scenario(**parameters)
        comparisons.append(
            {
                "name": variant.name,
                "assumptions": result["assumptions"],
                "totals": result["totals"],
                "summary": result["summary"].to_dict(orient="records"),
            }
        )
    run_id = store.save_run(
        "scenario_comparison",
        f"Comparison of {len(comparisons)} operating scenarios",
        {
            "scenarios": [
                {
                    "name": item["name"],
                    "assumptions": item["assumptions"],
                    "totals": item["totals"],
                }
                for item in comparisons
            ]
        },
    )
    return {"run_id": run_id, "scenarios": comparisons}


@app.post("/optimise")
def optimise(request: OptimisationRequest) -> dict:
    channels = (
        [item.model_dump() for item in request.channels]
        if request.channels is not None
        else None
    )
    try:
        result = optimise_budget(budget=request.budget, channels=channels)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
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
        "solver": result["solver"],
        "solver_status": result["solver_status"],
    }


@app.get("/runs")
def list_runs(
    limit: int = 50,
    run_type: str | None = None,
    search: str | None = None,
) -> list[dict]:
    """List decision runs with optional type and literal title/ID search."""
    return store.list_runs(limit=limit, run_type=run_type, search=search)


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Decision run not found.")
    return result


@app.get("/governance")
def list_governance(status: str | None = None, limit: int = 200) -> list[dict]:
    try:
        return governance_store.list_records(status=status, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/governance/summary")
def governance_summary() -> dict:
    return governance_store.summary()


@app.post("/governance")
def create_governance_record(payload: dict) -> dict:
    try:
        return governance_store.create(
            str(payload.get("run_id", "")),
            str(payload.get("owner", "")),
            str(payload.get("department", "")),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/governance/{governance_id}/transition")
def transition_governance_record(governance_id: str, payload: dict) -> dict:
    try:
        return governance_store.transition(
            governance_id,
            str(payload.get("status", "")),
            str(payload.get("actor", "")),
            str(payload.get("note", "")),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.patch("/governance/{governance_id}/assignment")
def update_governance_assignment(governance_id: str, payload: dict) -> dict:
    try:
        return governance_store.update_assignment(
            governance_id,
            str(payload.get("owner", "")),
            str(payload.get("department", "")),
            str(payload.get("actor", "")),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/governance/{governance_id}/events")
def governance_events(governance_id: str, limit: int = 200) -> list[dict]:
    if governance_store.get(governance_id) is None:
        raise HTTPException(status_code=404, detail="Governance record not found.")
    return governance_store.list_events(governance_id, limit=limit)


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


@app.post("/datasets/upload")
async def upload_dataset(
    file: Annotated[UploadFile, File()],
    dataset_group_id: Annotated[str | None, Form()] = None,
    description: Annotated[str, Form()] = "",
) -> dict:
    if not _upload_enabled():
        raise HTTPException(
            status_code=403,
            detail=(
                "Dataset uploads are disabled on this deployment. Enable "
                "ORION_ALLOW_DATA_UPLOAD only in a trusted, access-controlled environment."
            ),
        )
    filename = file.filename or "customer-upload.csv"
    try:
        content = await file.read(10 * 1024 * 1024 + 1)
        frame = read_customer_upload(filename, content)
    except (ValueError, UnicodeDecodeError, OSError, ImportError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="The file could not be parsed. Check that it is a valid CSV or XLSX workbook.",
        ) from exc
    finally:
        await file.close()

    try:
        metadata = dataset_store.save_dataset(
            filename,
            frame,
            dataset_group_id=dataset_group_id,
            description=description,
            source_type=Path(filename).suffix.lower().lstrip(".") or "upload",
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **metadata,
        "required_columns": sorted(
            ["age", "tenure_months", "monthly_spend", "support_tickets",
             "engagement_score", "discount_exposure", "campaign_treatment", "churn"]
        ),
        "optional_causal_columns": ["profit_12m", "campaign_treatment"],
        "message": "Dataset validated and saved. Uploaded records are not modified or imputed.",
    }


@app.get("/datasets")
def list_datasets(limit: int = 50) -> list[dict]:
    return dataset_store.list_datasets(limit)


@app.get("/datasets/groups")
def list_dataset_groups(limit: int = 100) -> list[dict]:
    return dataset_store.list_dataset_groups(limit)


@app.get("/datasets/groups/{dataset_group_id}/versions")
def list_dataset_versions(dataset_group_id: str) -> list[dict]:
    versions = dataset_store.list_dataset_versions(dataset_group_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Dataset collection not found.")
    return versions


@app.get("/datasets/groups/{dataset_group_id}/audit")
def list_dataset_audit(dataset_group_id: str, limit: int = 100) -> list[dict]:
    versions = dataset_store.list_dataset_versions(dataset_group_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Dataset collection not found.")
    return dataset_store.list_audit_events(dataset_group_id, limit)


@app.get("/datasets/{dataset_id}/preview")
def preview_dataset(dataset_id: str, limit: int = 20) -> dict:
    metadata, frame = _load_dataset(dataset_id)
    safe_limit = max(1, min(limit, 100))
    return {
        "dataset": metadata,
        "preview": frame.head(safe_limit).to_dict(orient="records"),
    }


@app.get("/datasets/{dataset_id}/overview")
def dataset_overview(dataset_id: str) -> dict:
    metadata, frame = _load_dataset(dataset_id)
    numeric_columns = [
        column
        for column in [
            "age",
            "tenure_months",
            "monthly_spend",
            "support_tickets",
            "engagement_score",
            "profit_12m",
        ]
        if column in frame.columns
    ]
    numeric_summary = []
    for column in numeric_columns:
        values = frame[column].astype(float)
        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        iqr = q3 - q1
        lower_fence = q1 - 1.5 * iqr
        upper_fence = q3 + 1.5 * iqr
        numeric_summary.append(
            {
                "column": column,
                "minimum": float(values.min()),
                "median": float(values.median()),
                "mean": float(values.mean()),
                "maximum": float(values.max()),
                "iqr_outlier_count": int(((values < lower_fence) | (values > upper_fence)).sum()),
            }
        )

    churn_counts = frame["churn"].value_counts().sort_index()
    churn_distribution = [
        {
            "class": "Churned" if int(label) == 1 else "Retained",
            "count": int(count),
            "share": float(count / len(frame)),
        }
        for label, count in churn_counts.items()
    ]
    missing_by_column = {
        str(column): int(count)
        for column, count in frame.isna().sum().items()
        if int(count) > 0
    }
    minority_share = float(churn_counts.min() / len(frame))
    quality_warnings = []
    if minority_share < 0.10:
        quality_warnings.append(
            "The minority churn class is below 10%; inspect stratification and class-sensitive metrics."
        )
    if any(item["iqr_outlier_count"] > 0 for item in numeric_summary):
        quality_warnings.append(
            "IQR outliers were detected. Review their context; they have not been removed or winsorised."
        )

    return {
        "dataset": metadata,
        "churn_rate": float(frame["churn"].mean()),
        "average_monthly_spend": float(frame["monthly_spend"].mean()),
        "average_tenure_months": float(frame["tenure_months"].mean()),
        "average_engagement": float(frame["engagement_score"].mean()),
        "churned_customers": int(frame["churn"].sum()),
        "retained_customers": int((frame["churn"] == 0).sum()),
        "causal_ready": set(COVARIATES + ["profit_12m", "campaign_treatment"]).issubset(
            frame.columns
        ),
        "data_quality": {
            "rows": int(len(frame)),
            "columns": int(len(frame.columns)),
            "missing_values_by_column": missing_by_column,
            "duplicate_customer_ids": int(frame["customer_id"].duplicated().sum()),
            "churn_distribution": churn_distribution,
            "numeric_summary": numeric_summary,
            "warnings": quality_warnings,
            "outliers_removed": False,
            "missing_values_imputed": False,
        },
        "data_source": "uploaded_dataset",
    }


@app.post("/datasets/{dataset_id}/model-comparison")
def dataset_model_comparison(dataset_id: str) -> dict:
    metadata, frame = _load_dataset(dataset_id)
    try:
        result = compare_churn_models(frame)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    predictions = result["predictions"].head(250).to_dict(orient="records")
    feature_importance = result["feature_importance"].to_dict(orient="records")
    payload = {
        "dataset_id": dataset_id,
        "filename": metadata["filename"],
        "best_model": result["best_model"],
        "models": result["models"],
        "feature_importance": feature_importance,
        "confusion_matrix": result["confusion_matrix"],
        "holdout_rows": result["holdout_rows"],
        "top_customer_risks": predictions[:50],
    }
    run_id = store.save_run(
        "model_comparison",
        f"Model comparison: {metadata['filename']}",
        payload,
    )
    return {
        **payload,
        "run_id": run_id,
        "predictions": predictions,
        "prediction_rows_returned": len(predictions),
        "prediction_rows_total": result["holdout_rows"],
        "note": "Risk scores are holdout predictions, not guaranteed future outcomes.",
    }


@app.get("/datasets/{dataset_id}/causal")
def dataset_causal_analysis(dataset_id: str) -> dict:
    metadata, frame = _load_dataset(dataset_id)
    required = set(COVARIATES + ["profit_12m", "campaign_treatment"])
    missing = sorted(required - set(frame.columns))
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Causal analysis requires additional columns: {', '.join(missing)}",
        )
    try:
        result = estimate_treatment_effect(frame)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    safe_result = {key: value for key, value in result.items() if key != "pseudo_outcomes"}
    run_id = store.save_run(
        "uploaded_dataset_causal",
        f"Causal analysis: {metadata['filename']}",
        {"dataset_id": dataset_id, **safe_result},
    )
    return {"run_id": run_id, "dataset": metadata, **safe_result}


@app.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: str) -> dict:
    if not dataset_store.delete_dataset(dataset_id):
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return {"deleted": True, "dataset_id": dataset_id}


def _dataset_executive_report_context(dataset_id: str) -> dict:
    """Build privacy-conscious executive report inputs for one stored dataset."""
    metadata, frame = _load_dataset(dataset_id)
    overview_result = dataset_overview(dataset_id)
    quality = overview_result["data_quality"]
    quality_rows = [
        {"Category": "Dataset", "Metric": "Rows", "Value": quality["rows"]},
        {"Category": "Dataset", "Metric": "Columns", "Value": quality["columns"]},
        {
            "Category": "Dataset",
            "Metric": "Duplicate customer IDs",
            "Value": quality["duplicate_customer_ids"],
        },
        {
            "Category": "Dataset",
            "Metric": "Missing values",
            "Value": sum(quality["missing_values_by_column"].values()),
        },
        {
            "Category": "Target",
            "Metric": "Churn rate",
            "Value": overview_result["churn_rate"],
        },
    ]
    for column, count in quality["missing_values_by_column"].items():
        quality_rows.append(
            {"Category": "Missingness", "Metric": column, "Value": count}
        )
    for item in quality["churn_distribution"]:
        quality_rows.append(
            {
                "Category": "Churn distribution",
                "Metric": item["class"],
                "Value": item["count"],
            }
        )
    for item in quality["numeric_summary"]:
        quality_rows.append(
            {
                "Category": "Numeric diagnostics",
                "Metric": f"{item['column']} · IQR outlier flags",
                "Value": item["iqr_outlier_count"],
            }
        )

    try:
        comparison = compare_churn_models(frame)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    model_result = {
        "models": comparison["models"],
        "feature_importance": comparison["feature_importance"],
    }
    headline_metrics = {
        "Customer records": int(len(frame)),
        "Average monthly spend": overview_result["average_monthly_spend"],
        "Average tenure (months)": overview_result["average_tenure_months"],
        "Average engagement": overview_result["average_engagement"],
        "Observed churn rate": overview_result["churn_rate"],
        "Retained customers": overview_result["retained_customers"],
        "Churned customers": overview_result["churned_customers"],
        "Best-performing model": comparison["best_model"],
        "Holdout ROC-AUC": comparison["best_metrics"]["roc_auc"],
        "Holdout average precision": comparison["best_metrics"]["average_precision"],
        "Holdout Brier score": comparison["best_metrics"]["brier_score"],
    }

    causal_result = None
    if overview_result["causal_ready"]:
        try:
            estimated = estimate_treatment_effect(frame)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        causal_result = {
            key: value for key, value in estimated.items() if key != "pseudo_outcomes"
        }
        headline_metrics["AIPW treatment-effect estimate"] = causal_result["estimate"]
        headline_metrics["AIPW 95% confidence interval"] = (
            f"{causal_result['ci_lower']:.3f} to {causal_result['ci_upper']:.3f}"
        )

    return {
        "dataset_name": metadata["filename"],
        "dataset": frame,
        "quality_summary": pd.DataFrame(quality_rows),
        "headline_metrics": headline_metrics,
        "model_result": model_result,
        "causal_result": causal_result,
    }


@app.get("/reports/datasets/{dataset_id}/executive.xlsx")
def dataset_executive_workbook(dataset_id: str) -> Response:
    report = _dataset_executive_report_context(dataset_id)
    content = build_analysis_workbook(**report)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="orion_dataset_executive_report.xlsx"'},
    )


@app.get("/reports/datasets/{dataset_id}/executive.html")
def dataset_executive_html(dataset_id: str) -> HTMLResponse:
    report = _dataset_executive_report_context(dataset_id)
    content = build_executive_html_report(
        dataset_name=report["dataset_name"],
        headline_metrics=report["headline_metrics"],
        quality_summary=report["quality_summary"],
        model_result=report["model_result"],
        causal_result=report["causal_result"],
    )
    return HTMLResponse(
        content=content,
        headers={"Content-Disposition": 'attachment; filename="orion_dataset_executive_report.html"'},
    )


def _selected_decision_records(payload: dict) -> list[dict]:
    raw_ids = payload.get("run_ids")
    if not isinstance(raw_ids, list) or not raw_ids:
        raise HTTPException(status_code=422, detail="Select at least one decision run to export.")
    if len(raw_ids) > 200:
        raise HTTPException(status_code=422, detail="A maximum of 200 decision runs can be exported.")
    run_ids = list(dict.fromkeys(str(value).strip() for value in raw_ids if str(value).strip()))
    if not run_ids:
        raise HTTPException(status_code=422, detail="No valid decision run identifiers were supplied.")
    records = []
    for run_id in run_ids:
        record = store.get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Decision run not found: {run_id}")
        records.append(record)
    return records


@app.post("/reports/decision-archive.xlsx")
def decision_archive_workbook(payload: dict) -> Response:
    records = _selected_decision_records(payload)
    content = build_decision_archive_workbook(records)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="orion_decision_archive.xlsx"'},
    )


@app.post("/reports/decision-archive.html")
def decision_archive_html(payload: dict) -> HTMLResponse:
    records = _selected_decision_records(payload)
    content = build_decision_archive_html_report(records)
    return HTMLResponse(
        content=content,
        headers={"Content-Disposition": 'attachment; filename="orion_decision_archive.html"'},
    )
