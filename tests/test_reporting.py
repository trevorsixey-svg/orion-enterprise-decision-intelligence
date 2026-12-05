from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

from orion.data import generate_enterprise_data
from orion.reporting import build_analysis_workbook, build_executive_html_report


def test_analysis_workbook_contains_expected_sheets_and_omits_raw_data_by_default():
    data = generate_enterprise_data(n=400, seed=71)
    quality = pd.DataFrame(
        [{"Field": "monthly_spend", "Median": 120.0, "IQR outlier flags": 2}]
    )
    content = build_analysis_workbook(
        dataset_name="Customer cohort",
        dataset=data,
        quality_summary=quality,
        headline_metrics={"Records": len(data), "Churn rate": float(data["churn"].mean())},
    )
    workbook = load_workbook(BytesIO(content), read_only=True)
    assert "Report Metadata" in workbook.sheetnames
    assert "Executive Summary" in workbook.sheetnames
    assert "Data Quality" in workbook.sheetnames
    assert "Customer Data" not in workbook.sheetnames
    workbook.close()


def test_analysis_workbook_can_include_explicitly_requested_data_and_sanitises_formulas():
    data = generate_enterprise_data(n=400, seed=72)
    data["external_label"] = ['=HYPERLINK("https://example.invalid")'] * len(data)
    content = build_analysis_workbook(
        dataset_name='=HYPERLINK("https://example.invalid")',
        dataset=data,
        quality_summary=pd.DataFrame([{"Field": "external_label"}]),
        headline_metrics={"Records": len(data)},
        include_customer_data=True,
    )
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=False)
    metadata_sheet = workbook["Report Metadata"]
    assert metadata_sheet["B2"].value.startswith("'")
    sheet = workbook["Customer Data"]
    external_column = list(data.columns).index("external_label") + 1
    assert sheet.cell(row=2, column=external_column).value.startswith("'")
    workbook.close()


def test_executive_html_report_escapes_dataset_names_and_contains_quality_review():
    html = build_executive_html_report(
        dataset_name="<script>alert('x')</script>",
        headline_metrics={"Records": 400},
        quality_summary=pd.DataFrame([{"Field": "monthly_spend", "Median": 120}]),
    )
    assert "<script>alert('x')</script>" not in html
    assert "&lt;script&gt;" in html
    assert "Data quality diagnostics" in html
    assert "No raw customer records included" in html



def _archive_records():
    return [
        {
            "run_id": "run-scenario-001",
            "run_type": "scenario",
            "created_at": "2026-12-01T10:00:00+00:00",
            "title": "Base scenario",
            "payload": {
                "assumptions": {
                    "months": 12,
                    "simulations": 5000,
                    "monthly_growth_rate": 0.012,
                    "marketing_lift": 0.003,
                    "gross_margin": 0.34,
                },
                "totals": {
                    "revenue_median": 3200000,
                    "revenue_p10": 2900000,
                    "revenue_p90": 3500000,
                    "profit_median": 180000,
                    "profit_p10": 90000,
                    "profit_p90": 270000,
                    "probability_positive_profit": 0.92,
                },
            },
        },
        {
            "run_id": "run-optimise-001",
            "run_type": "optimisation",
            "created_at": "2026-12-01T11:00:00+00:00",
            "title": "Budget allocation",
            "payload": {
                "budget": 100000,
                "allocated": 100000,
                "expected_contribution": 185000,
                "expected_net_contribution": 85000,
                "allocation": [
                    {
                        "channel": "=2+2",
                        "allocation": 60000,
                        "budget_share": 0.6,
                        "expected_contribution": 120000,
                    }
                ],
            },
        },
    ]


def test_decision_archive_workbook_contains_register_and_scenario_sheets():
    from orion.reporting import build_decision_archive_workbook

    workbook_bytes = build_decision_archive_workbook(_archive_records())
    workbook = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=False)
    assert "Report Metadata" in workbook.sheetnames
    assert "Decision Runs" in workbook.sheetnames
    assert "Scenario Comparison" in workbook.sheetnames
    assert "Optimisation Detail" in workbook.sheetnames
    optimisation = workbook["Optimisation Detail"]
    assert optimisation["F2"].value.startswith("'")
    workbook.close()


def test_decision_archive_html_report_escapes_untrusted_titles_and_includes_comparisons():
    from orion.reporting import build_decision_archive_html_report

    records = _archive_records()
    records[0]["title"] = "<script>alert('archive')</script>"
    html = build_decision_archive_html_report(records)
    assert "<script>alert('archive')</script>" not in html
    assert "&lt;script&gt;" in html
    assert "Scenario outcomes and assumptions" in html
    assert "Optimisation allocations" in html
    assert "No raw customer records included" in html
