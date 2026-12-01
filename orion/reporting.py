"""Executive HTML and Excel reporting for ORION customer analytics."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from io import BytesIO
from typing import Any

import pandas as pd


def _safe_excel_value(value: Any) -> Any:
    """Prefix spreadsheet formula-leading text so exports open as literal values."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _safe_excel_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.select_dtypes(include=["object", "string"]).columns:
        result[column] = result[column].map(_safe_excel_value)
    return result


def build_analysis_workbook(
    *,
    dataset_name: str,
    dataset: pd.DataFrame,
    quality_summary: pd.DataFrame,
    headline_metrics: dict[str, Any],
    model_result: dict[str, Any] | None = None,
    causal_result: dict[str, Any] | None = None,
    include_customer_data: bool = False,
) -> bytes:
    """Create a multi-sheet XLSX report; raw customer rows are excluded by default."""
    summary = pd.DataFrame(
        [{"Metric": key, "Value": value} for key, value in headline_metrics.items()]
    )
    metadata = pd.DataFrame(
        [
            {"Property": "Dataset", "Value": dataset_name},
            {"Property": "Rows", "Value": int(len(dataset))},
            {"Property": "Columns", "Value": int(len(dataset.columns))},
            {"Property": "Generated (UTC)", "Value": datetime.now(UTC).isoformat()},
            {"Property": "Raw customer data included", "Value": bool(include_customer_data)},
        ]
    )
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _safe_excel_frame(metadata).to_excel(writer, sheet_name="Report Metadata", index=False)
        _safe_excel_frame(summary).to_excel(writer, sheet_name="Executive Summary", index=False)
        _safe_excel_frame(quality_summary).to_excel(
            writer, sheet_name="Data Quality", index=False
        )

        if model_result:
            _safe_excel_frame(pd.DataFrame(model_result.get("models", []))).to_excel(
                writer, sheet_name="Model Benchmark", index=False
            )
            importance = model_result.get("feature_importance")
            if isinstance(importance, pd.DataFrame):
                _safe_excel_frame(importance).to_excel(
                    writer, sheet_name="Feature Importance", index=False
                )
            predictions = model_result.get("predictions")
            if isinstance(predictions, pd.DataFrame):
                _safe_excel_frame(predictions).to_excel(
                    writer, sheet_name="Holdout Risk", index=False
                )

        if causal_result:
            causal_metrics = {
                key: value
                for key, value in causal_result.items()
                if key not in {"pseudo_outcomes", "smd_before", "smd_after_ipw"}
            }
            pd.DataFrame(
                [{"Metric": key, "Value": value} for key, value in causal_metrics.items()]
            ).to_excel(writer, sheet_name="Causal Analysis", index=False)
            before = causal_result.get("smd_before", {})
            after = causal_result.get("smd_after_ipw", {})
            balance = pd.DataFrame(
                [
                    {
                        "Covariate": key,
                        "Absolute SMD before IPW": before.get(key),
                        "Absolute SMD after IPW": after.get(key),
                    }
                    for key in before
                ]
            )
            if not balance.empty:
                balance.to_excel(writer, sheet_name="Covariate Balance", index=False)

        if include_customer_data:
            _safe_excel_frame(dataset).to_excel(
                writer, sheet_name="Customer Data", index=False
            )

        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            for column_cells in worksheet.columns:
                values = [len(str(cell.value or "")) for cell in column_cells[:200]]
                width = min(max(max(values, default=10) + 2, 12), 42)
                worksheet.column_dimensions[column_cells[0].column_letter].width = width

    return buffer.getvalue()


def build_executive_html_report(
    *,
    dataset_name: str,
    headline_metrics: dict[str, Any],
    quality_summary: pd.DataFrame,
    model_result: dict[str, Any] | None = None,
    causal_result: dict[str, Any] | None = None,
) -> str:
    """Build a self-contained, print-friendly HTML report without raw customer rows."""
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    metric_rows = "".join(
        "<tr><th>" + escape(str(key)) + "</th><td>" + escape(str(value)) + "</td></tr>"
        for key, value in headline_metrics.items()
    )
    quality_html = quality_summary.to_html(
        index=False, border=0, classes="data", escape=True
    )
    model_html = ""
    if model_result:
        model_html = pd.DataFrame(model_result.get("models", [])).to_html(
            index=False, border=0, classes="data", escape=True
        )
    causal_html = ""
    if causal_result:
        causal_rows = []
        for key in (
            "estimate",
            "ci_lower",
            "ci_upper",
            "naive_difference",
            "sample_size",
            "treated_count",
            "control_count",
            "max_abs_smd_after_ipw",
        ):
            if key in causal_result:
                causal_rows.append(
                    "<tr><th>" + escape(key.replace("_", " ").title())
                    + "</th><td>" + escape(str(causal_result[key])) + "</td></tr>"
                )
        causal_html = "<table class='data'>" + "".join(causal_rows) + "</table>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ORION AI — Executive Analytics Report</title>
<style>
:root{{--ink:#17243a;--muted:#66758a;--line:#dce5ee;--teal:#087b78}}
*{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;color:var(--ink);font:14px/1.6 Inter,Arial,sans-serif}}
main{{max-width:1050px;margin:34px auto;padding:0 22px}}
header{{padding:30px 34px;border-radius:20px;color:white;background:linear-gradient(118deg,#101d31,#173c56 58%,#087b78);box-shadow:0 16px 36px #10243a20}}
.eyebrow{{font-size:10px;letter-spacing:.18em;font-weight:800;color:#bce9e6}}
h1{{font-size:32px;line-height:1.1;margin:10px 0}}header p{{color:#e1edf3;margin:0}}
.meta{{margin-top:16px;color:#c9dedf;font-size:11px}}
section{{margin-top:20px;padding:22px 24px;background:white;border:1px solid var(--line);border-radius:16px;box-shadow:0 5px 18px #18304a08}}
h2{{font-size:17px;margin:0 0 12px}}.data{{width:100%;border-collapse:collapse;font-size:12px}}
.data th,.data td{{text-align:left;padding:9px 10px;border-bottom:1px solid #e8edf3;vertical-align:top}}
.data th{{color:#51647a;background:#f7f9fc}}.data td{{color:#293a50}}
.note{{padding:12px 14px;border-left:3px solid var(--teal);background:#eef7f6;color:#38596a;border-radius:5px;font-size:12px}}
footer{{margin:20px 0 36px;color:var(--muted);font-size:11px}}
@media print{{body{{background:white}}main{{margin:0 auto;padding:0}}section,header{{break-inside:avoid;box-shadow:none}}button{{display:none}}}}
</style>
</head>
<body><main>
<header><div class="eyebrow">ORION AI · ENTERPRISE DECISION INTELLIGENCE</div>
<h1>Executive analytics report</h1>
<p>{escape(dataset_name)}</p><div class="meta">Generated {escape(generated)} · Summary and diagnostics only · No raw customer records included</div></header>
<section><h2>Executive summary</h2><table class="data">{metric_rows}</table></section>
<section><h2>Data quality diagnostics</h2>{quality_html}
<p class="note">Missing values and IQR outliers are reported for review. No records have been automatically removed, winsorised or imputed.</p></section>
{("<section><h2>Predictive model benchmark</h2>" + model_html + "</section>") if model_html else ""}
{("<section><h2>Causal analysis</h2>" + causal_html + "<p class='note'>Causal estimates depend on identification assumptions, including conditional exchangeability, positivity and consistency. Observational results should not be interpreted as proof of causation without supporting design and domain review.</p></section>") if causal_html else ""}
<footer>Prepared by ORION AI. This report is decision support, not an automated decision. Validate data provenance, assumptions and model limitations before operational use.</footer>
</main></body></html>"""



def summarise_decision_runs(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Flatten decision-run metadata and headline outputs for archive tables."""
    rows: list[dict[str, Any]] = []
    for record in records:
        payload = record.get("payload") or {}
        totals = payload.get("totals") or {}
        assumptions = payload.get("assumptions") or {}
        rows.append(
            {
                "Run ID": record.get("run_id", ""),
                "Run type": record.get("run_type", ""),
                "Title": record.get("title", ""),
                "Created (UTC)": record.get("created_at", ""),
                "Revenue median": totals.get("revenue_median"),
                "Profit median": totals.get("profit_median"),
                "Positive profit probability": totals.get("probability_positive_profit"),
                "Budget": payload.get("budget"),
                "Allocated": payload.get("allocated"),
                "Expected contribution": payload.get(
                    "expected_net_contribution", payload.get("expected_contribution")
                ),
                "Best model": payload.get("best_model"),
                "Dataset": payload.get("filename"),
                "Horizon (months)": assumptions.get("months"),
                "Simulations": assumptions.get("simulations"),
            }
        )
    return pd.DataFrame(rows)


def decision_scenario_comparison_rows(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Return comparable scenario outcomes from individual and grouped runs."""
    rows: list[dict[str, Any]] = []
    for record in records:
        payload = record.get("payload") or {}
        run_type = record.get("run_type", "")
        if run_type == "scenario":
            variants = [
                {
                    "name": record.get("title", "Scenario"),
                    "assumptions": payload.get("assumptions") or {},
                    "totals": payload.get("totals") or {},
                }
            ]
        elif run_type == "scenario_comparison":
            variants = payload.get("scenarios") or []
        else:
            continue
        for variant in variants:
            assumptions = variant.get("assumptions") or {}
            totals = variant.get("totals") or {}
            rows.append(
                {
                    "Run ID": record.get("run_id", ""),
                    "Scenario": variant.get("name", record.get("title", "")),
                    "Created (UTC)": record.get("created_at", ""),
                    "Months": assumptions.get("months"),
                    "Simulations": assumptions.get("simulations"),
                    "Monthly growth": assumptions.get("monthly_growth_rate"),
                    "Marketing lift": assumptions.get("marketing_lift"),
                    "Gross margin": assumptions.get("gross_margin"),
                    "Median revenue": totals.get("revenue_median"),
                    "P10 revenue": totals.get("revenue_p10"),
                    "P90 revenue": totals.get("revenue_p90"),
                    "Median profit": totals.get("profit_median"),
                    "P10 profit": totals.get("profit_p10"),
                    "P90 profit": totals.get("profit_p90"),
                    "Probability positive profit": totals.get("probability_positive_profit"),
                }
            )
    return pd.DataFrame(rows)


def decision_optimisation_rows(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Flatten optimisation channel allocations without including unrelated payloads."""
    rows: list[dict[str, Any]] = []
    for record in records:
        payload = record.get("payload") or {}
        if record.get("run_type") != "optimisation":
            continue
        for allocation in payload.get("allocation") or []:
            rows.append(
                {
                    "Run ID": record.get("run_id", ""),
                    "Title": record.get("title", ""),
                    "Created (UTC)": record.get("created_at", ""),
                    "Budget": payload.get("budget"),
                    "Allocated": payload.get("allocated"),
                    "Channel": allocation.get("channel"),
                    "Channel allocation": allocation.get("allocation"),
                    "Budget share": allocation.get("budget_share"),
                    "Expected contribution": allocation.get("expected_contribution"),
                }
            )
    return pd.DataFrame(rows)


def build_decision_archive_workbook(records: list[dict[str, Any]]) -> bytes:
    """Create a multi-sheet archive workbook from selected decision-run records."""
    runs = summarise_decision_runs(records)
    scenarios = decision_scenario_comparison_rows(records)
    allocations = decision_optimisation_rows(records)
    metadata = pd.DataFrame(
        [
            {"Property": "Report", "Value": "ORION AI Decision Archive"},
            {"Property": "Selected runs", "Value": len(records)},
            {"Property": "Generated (UTC)", "Value": datetime.now(UTC).isoformat()},
            {
                "Property": "Included run types",
                "Value": ", ".join(sorted({str(item.get("run_type", "")) for item in records})),
            },
            {"Property": "Raw customer records", "Value": "Not included"},
        ]
    )
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _safe_excel_frame(metadata).to_excel(writer, sheet_name="Report Metadata", index=False)
        _safe_excel_frame(runs).to_excel(writer, sheet_name="Decision Runs", index=False)
        if not scenarios.empty:
            _safe_excel_frame(scenarios).to_excel(
                writer, sheet_name="Scenario Comparison", index=False
            )
        if not allocations.empty:
            _safe_excel_frame(allocations).to_excel(
                writer, sheet_name="Optimisation Detail", index=False
            )
        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            for column_cells in worksheet.columns:
                values = [len(str(cell.value or "")) for cell in column_cells[:200]]
                width = min(max(max(values, default=10) + 2, 12), 42)
                worksheet.column_dimensions[column_cells[0].column_letter].width = width
    return buffer.getvalue()


def build_decision_archive_html_report(records: list[dict[str, Any]]) -> str:
    """Build a print-friendly, escaped HTML report for selected decision runs."""
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    runs = summarise_decision_runs(records)
    scenarios = decision_scenario_comparison_rows(records)
    allocations = decision_optimisation_rows(records)
    run_html = runs.to_html(index=False, border=0, classes="data", escape=True)
    scenario_html = (
        scenarios.to_html(index=False, border=0, classes="data", escape=True)
        if not scenarios.empty
        else "<p>No scenario simulation records were selected.</p>"
    )
    allocation_html = (
        allocations.to_html(index=False, border=0, classes="data", escape=True)
        if not allocations.empty
        else "<p>No optimisation records were selected.</p>"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ORION AI — Decision Archive Report</title>
<style>
:root{{--ink:#17243a;--muted:#66758a;--line:#dce5ee;--teal:#087b78}}
*{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;color:var(--ink);font:13px/1.55 Inter,Arial,sans-serif}}
main{{max-width:1180px;margin:30px auto;padding:0 20px}}
header{{padding:28px 32px;border-radius:18px;color:white;background:linear-gradient(118deg,#101d31,#173c56 58%,#087b78)}}
.eyebrow{{font-size:10px;letter-spacing:.18em;font-weight:800;color:#bce9e6}}h1{{font-size:30px;margin:9px 0}}header p{{margin:0;color:#e1edf3}}.meta{{margin-top:13px;color:#c9dedf;font-size:10px}}
section{{margin-top:18px;padding:20px 22px;background:white;border:1px solid var(--line);border-radius:14px;overflow-x:auto}}
h2{{font-size:16px;margin:0 0 12px}}.data{{width:100%;border-collapse:collapse;font-size:10px}}.data th,.data td{{text-align:left;padding:8px;border-bottom:1px solid #e8edf3;vertical-align:top}}.data th{{background:#f7f9fc;color:#51647a}}.data td{{color:#293a50}}
.note{{padding:11px 13px;border-left:3px solid var(--teal);background:#eef7f6;color:#38596a;border-radius:5px;font-size:11px}}footer{{margin:18px 0 30px;color:var(--muted);font-size:10px}}
@media print{{body{{background:white}}main{{margin:0 auto;padding:0}}header,section{{break-inside:avoid;box-shadow:none}}}}
</style></head><body><main>
<header><div class="eyebrow">ORION AI · GOVERNANCE & DECISION INTELLIGENCE</div><h1>Decision archive report</h1><p>Selected scenario, optimisation and analytical run records</p><div class="meta">Generated {escape(generated)} · {len(records)} selected records · No raw customer records included</div></header>
<section><h2>Decision run register</h2>{run_html}</section>
<section><h2>Scenario outcomes and assumptions</h2>{scenario_html}</section>
<section><h2>Optimisation allocations</h2>{allocation_html}</section>
<section><p class="note">Historical model and scenario outputs are decision-support evidence, not guarantees of future performance. Compare runs only when their data, assumptions, simulation settings and methodology are sufficiently comparable.</p></section>
<footer>Prepared by ORION AI. Confirm data provenance, assumptions and model limitations before operational use.</footer>
</main></body></html>"""
