# ORION AI — SaaS Frontend

A dedicated Next.js application for the ORION AI decision-intelligence platform. The existing Python analytics modules and FastAPI service remain the source of truth for calculations.

## Deployment readiness

The Next.js frontend source is ready and its GitHub type-check/production-build workflow passes. A public frontend URL has not yet been configured. To deploy, open [Vercel New Project](https://vercel.com/new), import this existing GitHub repository, set the Root Directory to `frontend`, and use the Next.js framework preset.

Set the production environment variable `ORION_API_URL` to the base URL of the separately hosted HTTPS FastAPI service. The API must be deployed and its `/health` endpoint verified before the frontend can provide live data. Do not use the Streamlit application URL as the API URL.

Before exposing the API publicly, add request rate limits, restrict mutation/upload endpoints for the public demo, and choose a persistence strategy. The current backend uses SQLite and does not provide authenticated user accounts; a free host's ephemeral filesystem may lose saved state after a restart.

## Local development

1. Start the FastAPI service from the repository root:

       python -m pip install -r requirements.txt
       uvicorn orion.api:app --reload --host 127.0.0.1 --port 8000

2. In a second terminal:

       cd frontend
       npm install
       cp .env.example .env.local
       npm run dev

3. Open http://localhost:3000.

On Windows PowerShell, copy the environment file with:

       Copy-Item .env.example .env.local

Set ORION_API_URL to the FastAPI base URL. The Next.js server proxies requests, so the browser does not call the Python API directly and does not require permissive CORS settings.

## Production deployment

Deploy the frontend as a separate Next.js application (Vercel is supported):

- Root directory: frontend
- Build command: npm run build
- Install command: npm install
- Environment variable: ORION_API_URL=https://YOUR-ORION-API-HOST

Deploy the Python service separately and expose its FastAPI base URL over HTTPS. Do not include /docs or a trailing endpoint path in ORION_API_URL.

## Workspaces

Executive overview with customer cohort analytics, predictive churn, AIPW causal analysis, revenue forecasting, Bayesian experiment comparison, Monte Carlo scenarios, constrained allocation, decision archive and decision governance.

## Data and governance

The default UI clearly identifies itself as a preview when no backend is connected. It does not claim preview figures are live business data. The Python service currently generates synthetic enterprise data; connect an approved data source only after adding authentication, authorisation and appropriate privacy controls.


## Decision archive

The Decision Archive supports client-side title/ID search, run-type filters, CSV export of the filtered register, multi-select run inspection and scenario outcome comparison. It retrieves full run payloads from the FastAPI service only when selected.


## Dataset lineage and governance

The Next.js Data Workbench surfaces the backend's versioned dataset collections, immutable version history, SHA-256 content and schema fingerprints, version descriptions and dataset activity events. Users can append a validated upload to an existing collection, inspect prior versions, load an earlier version for analysis, compare schema fingerprints and review retained audit events.

Fingerprint values identify stored content and schema representations. They are not access controls or proof of data correctness. Dataset uploads remain disabled by default on public deployments; enable them only in a trusted, access-controlled environment.


## Executive reporting

The Data Workbench can generate downloadable HTML and Excel executive reports for a selected dataset. Reports include headline metrics, data-quality diagnostics, three-model benchmark results, feature importance and AIPW diagnostics when the dataset contains the required causal fields. Raw customer rows are excluded.

The Decision Archive can export selected saved runs to an HTML report or a multi-sheet Excel workbook covering the decision register, scenario comparisons and optimisation allocations.

## Decision governance

The Decision Governance workspace supports registering saved decisions, assigning owners and departments, submitting decisions for review, recording approval or rejection notes and inspecting audit events. This is a demonstration workflow: actor names are self-reported and are not authenticated identities. Do not use it as a production authorisation control.
