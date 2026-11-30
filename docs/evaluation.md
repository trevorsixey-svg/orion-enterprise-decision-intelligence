# Evaluation Protocol

## Automated verification

The test suite covers:

- Seed reproducibility and simulation metadata isolation.
- Data validation and minimum sample constraints.
- Predictive metric ranges and feature-importance output.
- Recovery of the simulated treatment effect within a defined tolerance.
- Treatment-group validation and covariate-balance diagnostics.
- Chronological forecast output and holdout metrics.
- Bayesian posterior ordering and probability bounds.
- Monte Carlo quantile ordering and deterministic output.
- Optimisation budget feasibility and allocation constraints.
- SQLite persistence and FastAPI request validation.

## Manual evaluation

1. Run the same synthetic data generator twice with the same seed and compare results.
2. Compare the AIPW estimate with the simulation's known average treatment effect stored in dataset metadata.
3. Inspect propensity-score range and covariate balance before and after weighting.
4. Compare forecast MAE with the seasonal-naive benchmark.
5. Change Bayesian priors and conversion counts to observe posterior sensitivity.
6. Increase scenario volatility and compare the 10th–90th percentile range.
7. Vary the budget and verify that channel bounds and total allocation remain feasible.
8. Inspect saved decision runs and API responses.

## Interpretation

Automated tests validate implementation properties on synthetic data. They do not establish external validity, production performance, causal identification in real organisations, forecast calibration or the correctness of business assumptions. All results require context-specific validation before use.
