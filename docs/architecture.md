# ORION AI System Architecture

## Architectural approach

ORION AI uses a modular, layered architecture. Analytical engines are independent Python modules, while the Streamlit interface and FastAPI service call the same functions. This prevents the user interface and API from maintaining separate implementations of the statistical methods.

## Layers

| Layer | Components | Responsibility |
|---|---|---|
| Data | orion.data | Seeded synthetic customer and monthly revenue generation |
| Predictive | orion.predictive | Churn classifier, holdout metrics and permutation importance |
| Causal | orion.causal | Cross-fitted propensity/outcome models and AIPW estimation |
| Forecasting | orion.forecasting | Lag features, recursive forecasts and chronological validation |
| Bayesian | orion.bayesian | Beta-Binomial posterior comparison |
| Simulation | orion.scenarios | Monte Carlo revenue and profit distributions |
| Optimisation | orion.optimisation | SciPy HiGHS constrained linear programming |
| Persistence | orion.storage | SQLite decision-run archive |
| Application | app.py | Executive and analytical Streamlit workspaces |
| API | orion.api | FastAPI endpoints and Pydantic request validation |

## Data flow

1. Deterministic generators produce synthetic customer observations and monthly revenue.
2. The executive workspace summarises the generated data.
3. Each analytical module receives a DataFrame or validated request and returns structured results.
4. Streamlit renders metrics, diagnostics, charts and downloadable outputs.
5. FastAPI exposes the same engines for programmatic access.
6. Scenario and optimisation runs are stored as JSON payloads in SQLite.

## Design principles

- Reproducible random seeds and explicit synthetic-data provenance.
- Separation of predictive association and causal estimands.
- Cross-fitting for nuisance models in the AIPW estimator.
- Chronological rather than random validation for time-series forecasting.
- Explicit posterior probabilities and credible intervals for Bayesian comparisons.
- Quantile summaries for Monte Carlo uncertainty.
- Solver-backed optimisation with declared objective and constraints.
- No paid service or external credential required for the core workflow.

## Deployment considerations

The reference application is suitable for local execution and controlled demonstration deployment. Public production deployment would require user authentication, tenant isolation, stronger database operations, monitoring, access controls and a documented data-retention policy.
