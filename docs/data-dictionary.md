# Synthetic Data Dictionary

## Customer-level dataset

The customer dataset is generated deterministically and contains no real personal or commercial records.

| Field | Type | Description |
|---|---|---|
| customer_id | string | Synthetic row identifier |
| age | integer | Simulated customer age |
| tenure_months | integer | Relationship tenure in months |
| monthly_spend | float | Simulated monthly customer spend |
| support_tickets | integer | Support interactions |
| engagement_score | float | Simulated engagement score from 0 to 100 |
| discount_exposure | integer | Binary discount exposure indicator |
| campaign_treatment | integer | Binary campaign assignment |
| profit_12m | float | Simulated 12-month profit outcome |
| churn | integer | Binary churn outcome |

The generator also stores simulation truth in DataFrame.attrs["simulation_truth"] for evaluation. This metadata is not a model feature or exported customer column.

## Monthly revenue dataset

| Field | Type | Description |
|---|---|---|
| date | datetime | Month-start observation date |
| revenue | float | Simulated monthly revenue |
| orders | integer | Simulated order count |

## Data boundaries

All values are generated from explicit random distributions and formulas. They are intended to test engineering and analytical workflows, not to represent a particular company, market or customer population.
