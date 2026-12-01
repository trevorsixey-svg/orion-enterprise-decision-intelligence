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
