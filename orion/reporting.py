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
