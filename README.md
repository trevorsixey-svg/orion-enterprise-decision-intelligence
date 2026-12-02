# ORION AI
### Enterprise Decision Intelligence & Causal Analytics Platform

> **Access note:** Anonymous requests currently redirect to Streamlit Community Cloud sign-in. To make this application publicly viewable, change its Sharing setting to **This app is public and searchable** in Streamlit Community Cloud.


ORION AI is an integrated decision-support workbench combining predictive modelling, treatment-effect estimation, probabilistic forecasting, Bayesian experimentation, Monte Carlo scenario analysis and constrained resource allocation.

It is designed as a reproducible engineering demonstrator: the included enterprise data are synthetic, simulation ground truth is documented, and analytical outputs are presented with uncertainty and interpretation boundaries.

<p>
  <a href="https://orion-enterprise-decision-intelligence-uvgg9dazrf2mgpfxfzdyrq.streamlit.app/"><img src="https://img.shields.io/badge/APP_URL-SIGN--IN_REQUIRED-64748B?style=for-the-badge&logo=streamlit&logoColor=white" alt="ORION AI Streamlit app URL; sign-in currently required"></a>
  <a href="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions"><img src="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions/workflows/ci.yml/badge.svg" alt="ORION AI CI"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11 or newer">
  <img src="https://img.shields.io/badge/License-MIT-16877F?style=for-the-badge" alt="MIT licence">
</p>

**Streamlit app URL (sign-in currently required):** [Open ORION AI](https://orion-enterprise-decision-intelligence-uvgg9dazrf2mgpfxfzdyrq.streamlit.app/)

The separate Next.js frontend is a distinct deployment target. It requires the frontend to be deployed with `ORION_API_URL` pointing to a separately hosted HTTPS FastAPI service.

<p>
  <a href="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions"><img src="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions/workflows/ci.yml/badge.svg" alt="ORION AI Python CI"></a>
  <a href="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions/workflows/frontend.yml"><img src="https://github.com/trevorsixey-svg/orion-enterprise-decision-intelligence/actions/workflows/frontend.yml/badge.svg" alt="ORION AI Frontend CI"></a>
  <img src="https://img.shields.io/badge/Frontend-Next.js%20%2B%20React-111827?style=flat-square&logo=nextdotjs" alt="Next.js frontend">
</p>

## Platform modules

| Module | Capability |
|---|---|
| Executive Intelligence | Enterprise KPIs, tenure/spend cohort insights and decision context |
| Predictive Intelligence | Churn-risk classification, model evaluation and feature importance |
| Data Workbench | Validated CSV/XLSX customer imports, dataset library, three-model comparison and customer-level holdout risk |
| Causal Intelligence | Cross-fitted augmented inverse-probability weighting (AIPW), confidence intervals and covariate balance |
| Forecasting | Lag-based revenue forecasting, temporal holdout evaluation and prediction bands |
| Bayesian Lab | Beta-binomial conversion comparison and posterior probability of improvement |
| Scenario Studio | Side-by-side downside, base and upside Monte Carlo comparisons |
| Optimisation Engine | Linear-programming resource allocation with editable channel returns and share bounds |
| Decision Archive | Searchable SQLite decision history, comparisons and downloadable reports |
| Decision Governance | Decision ownership, submit/review workflow and auditable status history |



## Decision archive and executive governance

The Streamlit and Next.js decision archives support searching by run title or identifier, filtering by analytical run type, inspecting saved payloads, comparing scenario outcomes and exporting selected records. Archive exports include a decision register, scenario assumptions and percentile outcomes, and optimisation channel allocations. Raw customer-level data is not included in decision archive exports.

The API supports:

- GET /runs?limit=200
- GET /runs?run_type=scenario
- GET /runs?search=budget%20allocation
- GET /runs/{run_id}

Scenario comparisons include median, 10th-percentile and 90th-percentile revenue/profit outcomes and the simulated probability of positive cumulative profit. Compare results only when underlying data, assumptions, horizon and simulation settings are sufficiently aligned.

## Reporting, interactive analytics and dataset management

The Next.js frontend now exposes downloadable summary-only HTML and Excel executive reports for saved datasets, plus selected decision-archive exports. Decision governance is available as a visible workflow workspace for registering runs, assigning owners, submitting decisions and recording review events. Governance actor names remain self-reported in this unauthenticated portfolio demonstrator.

The Streamlit Data Workbench includes an interactive scatter/segment explorer, field-level quality diagnostics, an explicit local SQLite dataset library, and downloadable executive reporting.

- Save validated CSV/XLSX datasets to the local SQLite library only after an explicit user action; reload or delete saved datasets from the library.
- Explore numeric relationships and segment summaries with interactive Plotly charts.
- Generate a print-friendly HTML executive report and a multi-sheet Excel workbook covering metadata, executive metrics, data quality, model benchmark, feature importance, holdout risk and causal diagnostics.
- Raw customer-level rows are excluded from reports by default. Including them in the Excel workbook requires an explicit opt-in.
- Excel exports neutralise formula-leading text cells. The local SQLite reference store is not encrypted; do not store personal or confidential customer data in an untrusted/public deployment.

## Technology

Python · NumPy · Pandas · SciPy · scikit-learn · Streamlit · Plotly · FastAPI · Pydantic · SQLite · Pytest · Ruff · Docker · GitHub Actions

The core platform does not require a paid API or hosted model. Optional advanced libraries are declared as extras rather than mandatory dependencies.



## Streamlit data workbench

The main Streamlit application (app.py) now includes a **Data Workbench** workspace in the sidebar. It supports:

- Built-in synthetic customer cohort or in-session CSV/XLSX upload.
- Data-quality profile: class balance, missing values, duplicate IDs and IQR outlier flags.
- Three-model churn benchmark: logistic regression, random forest and gradient boosting.
- Holdout confusion matrix, permutation importance and customer-level risk export.
- Cross-fitted AIPW treatment-effect analysis when the outcome and treatment columns are available.
- Dataset preview and CSV export.

Uploaded files are validated and held in the Streamlit session only; they are not persisted by this page. Use synthetic or authorised non-sensitive data. The workbench does not silently impute missing values or remove outliers.

## Premium SaaS frontend

A dedicated Next.js application is available in **frontend/**. It provides a branded enterprise decision workspace while retaining the Python analytical engines as the calculation layer.

### Run the full platform locally

Start the API from the repository root:

    python -m pip install -r requirements.txt
    Copy-Item .env.example .env

For trusted local testing only, edit .env and set ORION_ALLOW_DATA_UPLOAD=true. Then start the API:

    uvicorn orion.api:app --reload --host 127.0.0.1 --port 8000

In a second terminal:

    cd frontend
    npm install
    cp .env.example .env.local
    npm run dev

Open http://localhost:3000. Configure ORION_API_URL in frontend/.env.local to point to the FastAPI service. The Next.js server proxies API calls.

For local-only customer dataset imports, set ORION_ALLOW_DATA_UPLOAD=true in the backend environment. Uploads remain disabled by default. Use synthetic or authorised non-sensitive data only; the reference SQLite database is not encrypted.

### Deploy the frontend

Deploy frontend/ as a separate Next.js project (Vercel is supported). Set the root directory to frontend and configure ORION_API_URL to the HTTPS base URL of the deployed FastAPI service. See frontend/README.md for details.

The original Streamlit workbench remains available as an analytical reference interface. The dedicated frontend is the premium product experience.

## Architecture

- **Data layer:** deterministic synthetic data plus validated CSV/XLSX customer imports stored as compressed SQLite records.
- **Analytics layer:** isolated modules for prediction, causal estimation, forecasting, Bayesian analysis, simulation and optimisation.
- **Application layer:** Streamlit analytical workspace with session-backed results.
- **Service layer:** FastAPI endpoints exposing the same analytical engines.
- **Persistence layer:** SQLite decision-run archive and customer dataset library.
- **Quality layer:** unit and integration tests across Python 3.11, 3.12 and 3.13.

See the System Architecture and Methodology documents in the docs directory.

## Quick start

Requires Python 3.11 or newer.

### Windows PowerShell

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements-dev.txt
    streamlit run app.py

### macOS and Linux

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    streamlit run app.py

The app uses deterministic synthetic data and runs locally without API keys.

## Run the API

    uvicorn orion.api:app --host 127.0.0.1 --port 8000

Interactive API documentation is available at http://127.0.0.1:8000/docs.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service health |
| GET | /overview | Executive KPIs |
| GET | /segments | Tenure and spend cohort summaries |
| GET | /predictive | Churn model metrics and feature importance |
| GET | /causal | AIPW treatment-effect estimate |
| GET | /forecast | Revenue forecast and holdout metrics |
| POST | /scenario | Monte Carlo scenario simulation |
| POST | /optimise | Constrained resource allocation |
| GET | /runs | Recent saved decision runs |
| GET | /runs/{run_id} | Retrieve one saved run |
| GET | /reports/datasets/{dataset_id}/executive.xlsx | Summary-only dataset executive workbook |
| GET | /reports/datasets/{dataset_id}/executive.html | Summary-only dataset executive HTML report |
| POST | /reports/decision-archive.xlsx | Export selected decision runs to Excel |
| POST | /reports/decision-archive.html | Export selected decision runs to HTML |
| GET | /governance | Decision governance register |
| GET | /governance/summary | Governance status counts |
| POST | /governance | Register a saved decision |
| POST | /governance/{governance_id}/transition | Submit, approve, reject or return a decision to draft |
| GET | /governance/{governance_id}/events | Retrieve governance audit events |
| POST | /scenario/compare | Compare two to five Monte Carlo scenarios |
| POST | /datasets/upload | Validate and persist a CSV/XLSX customer dataset (disabled by default) |
| GET | /datasets | List saved datasets |
| GET | /datasets/{dataset_id}/preview | Preview validated customer rows |
| GET | /datasets/{dataset_id}/overview | Dataset summary and causal-readiness check |
| POST | /datasets/{dataset_id}/model-comparison | Compare logistic regression, random forest and gradient boosting |
| GET | /datasets/{dataset_id}/causal | Run AIPW when required outcome and treatment columns exist |
| DELETE | /datasets/{dataset_id} | Delete a saved dataset |

## Run quality checks

    python -m pytest -q
    ruff check .

GitHub Actions runs tests and lint checks on Python 3.11, 3.12 and 3.13.

## Reproducibility and evaluation

The synthetic generator uses explicit random seeds. It stores the known average treatment effect as dataset metadata for simulation validation; this value is not included as a model feature. Predictive modelling uses a stratified holdout, forecasting uses a chronological holdout, causal estimation uses cross-fitting, and scenario analysis uses seeded Monte Carlo draws.

The model metrics and simulation outputs are diagnostics for this synthetic demonstrator. They are not evidence of production performance or guaranteed business outcomes. See the Evaluation Protocol.

## Responsible use

- All generated enterprise records are synthetic and do not describe real customers or organisations.
- Predictive probabilities are not causal explanations.
- AIPW estimates depend on measured confounders, overlap, model specification and identification assumptions.
- Forecast intervals are approximate residual-based bands, not calibrated guarantees.
- Bayesian results depend on the chosen prior and experiment design.
- Scenario results depend on user-specified assumptions and simulation distributions.
- Optimisation results are only as credible as the supplied returns, constraints and objective.
- Human review is required before operational, financial or high-impact decisions.

See Responsible Use in the docs directory.

## Optional extensions

Install optional packages only when experimenting with their additional methods:

- pip install -e ".[causal]" for DoWhy-based causal graph extensions.
- pip install -e ".[bayesian]" for PyMC probabilistic models.
- pip install -e ".[explainability]" for SHAP explanations.
- pip install -e ".[optimisation]" for OR-Tools optimisation extensions.

The core implementation remains functional without these extras.

## Licence

MIT. See LICENSE.


## Data quality review

Uploaded customer cohorts now include structural checks, churn class balance, numeric summaries and IQR outlier flags. The platform does not silently impute missing values or remove outliers.



## Dataset versioning and provenance

The Data Workbench dataset library now supports logical dataset collections with immutable numbered versions.

- Create a new dataset collection or append a version to an existing collection.
- Record a version description and upload source type.
- Retain row count, column list, UTC creation timestamp and SHA-256 content/schema fingerprints.
- Inspect collection version history and compare row counts, schema fingerprints and content fingerprints.
- Review dataset create, version-create and version-delete events in the activity log.
- Migrate existing SQLite dataset rows to version 1 without discarding stored data.
- Reject unchanged content when it is submitted as a new version of the same collection.

The reference SQLite database remains local and unencrypted. Streamlit Community Cloud storage may not be durable across rebuilds unless persistent storage is configured. Do not use this local reference library for confidential or regulated customer records.


## Executive scorecards and decision governance

The Streamlit Executive Overview now displays synthetic operating KPIs alongside saved-decision activity and approval-pipeline counts. These are explicitly separated: operating KPIs come from the seeded synthetic dataset; governance counts come from decision records in the local SQLite database.

The Decision Governance workspace supports:
- Registering a saved scenario or optimisation with a named owner and department.
- Draft → submitted → approved/rejected workflow transitions.
- Returning rejected decisions to draft for revision.
- Required review rationale for approval and rejection.
- Assignment changes before approval.
- A per-decision event log with actor name, action, timestamp and details.
- Approved-record locking against reassignment and further transitions.

Important boundary: owner, submitter and reviewer names are self-reported fields, not authenticated identities. This portfolio demonstration does not provide secure user login, role-based authorisation, independent approval separation, tamper-proof audit storage or legally binding approvals. Deploy those controls before real organisational use.


## OIDC sign-in and workspace roles

The Streamlit interface now includes optional native OpenID Connect sign-in and an email allowlist with admin, analyst, approver and viewer navigation roles. See docs/oidc-authentication.md for the Google OIDC and Streamlit Community Cloud secrets configuration.

Authentication is opt-in until the identity provider and secrets are configured. This is not yet complete multi-tenant authorisation: the API and shared SQLite stores are not scoped by organisation, and governance actor names remain self-reported. Do not use the current reference build for confidential or regulated multi-tenant workloads.
