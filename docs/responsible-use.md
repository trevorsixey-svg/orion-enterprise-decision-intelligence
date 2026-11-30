# Responsible Use and Governance

## Synthetic-data provenance

All included customer and revenue records are synthetic. They must not be described as real customer observations, company performance or market benchmarks. The treatment-effect truth is retained only as simulation metadata to validate the estimator.

## Predictive modelling

A churn score is a model-based risk estimate, not a reason by itself to deny a service, increase prices or target a person. Check subgroup performance, calibration, data quality and relevant legal requirements before any real deployment.

## Causal inference

AIPW does not remove the need for a defensible causal design. Unmeasured confounding, poor overlap, post-treatment adjustment, interference, inconsistent treatment definitions or selection bias can invalidate interpretation. Report the estimand, assumptions and sensitivity analyses.

## Forecasting and simulation

Forecasts and scenario distributions depend on historical patterns and chosen uncertainty assumptions. Structural breaks, seasonality changes, inflation, competitive actions and unexpected events can make results unreliable. Prediction bands and Monte Carlo quantiles are not guarantees.

## Bayesian analysis

Posterior conclusions depend on prior distributions, likelihood assumptions, sample size and experiment design. Do not equate a high posterior probability with practical or commercial significance.

## Optimisation

An optimal allocation under an illustrative linear objective is not necessarily an optimal real-world decision. Validate marginal returns, operational capacity, fairness constraints, contractual restrictions and strategic priorities before implementation.

## Data protection and human oversight

Do not upload confidential or personal data into this reference application. A production version requires authentication, authorisation, data minimisation, encryption, retention controls, security monitoring and human review. The platform is decision support, not autonomous authority for high-impact decisions.
