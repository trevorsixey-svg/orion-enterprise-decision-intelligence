# ORION AI REST API

Local base URL: http://127.0.0.1:8000

## GET /health

Returns service status and version.

## GET /overview

Returns record count, average spend, average 12-month profit, churn rate, campaign assignment rate and latest monthly revenue.

## GET /predictive

Runs the churn classifier and returns holdout metrics, permutation importance and confusion matrix.

## GET /causal

Runs the cross-fitted AIPW estimator and returns the ATE, bootstrap interval, naive difference, propensity diagnostics and covariate balance.

## GET /forecast?horizon=12

Returns a forward revenue forecast and chronological holdout metrics. Horizon must be between 1 and 24.

## POST /scenario

Example request:

    {
      "base_monthly_revenue": 250000,
      "gross_margin": 0.34,
      "fixed_monthly_cost": 120000,
      "monthly_growth_rate": 0.012,
      "marketing_lift": 0.003,
      "months": 12,
      "simulations": 5000,
      "seed": 42
    }

Returns monthly quantiles, cumulative totals and a saved run identifier.

## POST /optimise

Example request:

    {"budget": 500000}

Returns channel allocations, expected contribution and a saved run identifier.

## GET /runs

Lists recent scenario and optimisation runs.

## GET /runs/{run_id}

Returns the saved decision-run payload or HTTP 404.

The reference API has no authentication and should not be exposed publicly without appropriate access controls.


## POST /scenario/compare

Compare two to five named scenario variants. Each variant accepts the same assumptions as POST /scenario plus a required name. Returns cumulative distributions and monthly quantiles for each case, and saves a comparison record.

## POST /optimise

The request may include a channels array. Each channel requires:

- channel: display name
- marginal_return: positive objective coefficient
- min_share: minimum proportion of total budget
- max_share: maximum proportion of total budget

The minimum shares must sum to no more than 1, and maximum shares must sum to at least 1. If channels are omitted, the reference channel assumptions are used.

## Customer dataset management

Dataset uploads are disabled unless the backend environment variable ORION_ALLOW_DATA_UPLOAD=true is explicitly set. Do not enable public uploads without authentication, access controls, encrypted storage and retention policies.

- POST /datasets/upload — multipart file field named file; supports CSV and XLSX, maximum 10 MB, 25,000 rows and 60 columns.
- GET /datasets — list saved dataset metadata.
- GET /datasets/{dataset_id}/preview?limit=20 — return a bounded preview.
- GET /datasets/{dataset_id}/overview — dataset summary and causal-readiness check.
- POST /datasets/{dataset_id}/model-comparison — compare Logistic Regression, Random Forest and Gradient Boosting on one stratified holdout; returns up to 250 customer-level holdout predictions.
- GET /datasets/{dataset_id}/causal — run AIPW only when the uploaded dataset includes the required covariates, profit_12m and campaign_treatment.
- DELETE /datasets/{dataset_id} — delete the stored dataset.

The predictive upload schema requires age, tenure_months, monthly_spend, support_tickets, engagement_score, discount_exposure, campaign_treatment and churn. A unique customer_id is generated when absent. Invalid or missing required values are rejected rather than imputed.


## Decision archive search

- GET /runs?limit=100&run_type=scenario — filter by exact run type.
- GET /runs?limit=100&search=budget — case-insensitive literal search across title and run ID.
- GET /runs/{run_id} — retrieve the full saved decision payload.

The archive list is capped at 200 records per request. Search terms are truncated to 120 characters. Results are ordered newest first.
