"""Cross-fitted augmented inverse-probability weighted treatment-effect estimation."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

COVARIATES = [
    "age",
    "tenure_months",
    "monthly_spend",
    "support_tickets",
    "engagement_score",
    "discount_exposure",
]


def _standardised_mean_difference(
    x: np.ndarray,
    treatment: np.ndarray,
    weights: np.ndarray | None = None,
) -> float:
    """Calculate the absolute weighted standardised mean difference."""
    control = treatment == 0
    treated = treatment == 1
    if weights is None:
        weights = np.ones(len(treatment), dtype=float)
    w0 = weights[control]
    w1 = weights[treated]
    x0 = x[control]
    x1 = x[treated]
    mean0 = np.average(x0, weights=w0)
    mean1 = np.average(x1, weights=w1)
    var0 = np.average((x0 - mean0) ** 2, weights=w0)
    var1 = np.average((x1 - mean1) ** 2, weights=w1)
    pooled = np.sqrt((var0 + var1) / 2)
    if pooled <= 1e-12:
        return 0.0
    return float(abs(mean1 - mean0) / pooled)


def estimate_treatment_effect(
    data: pd.DataFrame,
    outcome: str = "profit_12m",
    treatment_column: str = "campaign_treatment",
    seed: int = 42,
    folds: int = 3,
    bootstrap_draws: int = 600,
) -> dict:
    """Estimate the average treatment effect using cross-fitted AIPW pseudo-outcomes.

    Identification requires conditional exchangeability, treatment positivity,
    consistency and correctly measured pre-treatment covariates.
    """
    required = set(COVARIATES + [outcome, treatment_column])
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")

    frame = data[list(COVARIATES) + [outcome, treatment_column]].dropna().copy()
    x = frame[COVARIATES].to_numpy(dtype=float)
    y = frame[outcome].to_numpy(dtype=float)
    treatment = frame[treatment_column].to_numpy(dtype=int)
    if set(np.unique(treatment)) != {0, 1}:
        raise ValueError("Treatment must contain both 0 and 1.")
    if min(np.sum(treatment == 0), np.sum(treatment == 1)) < folds * 10:
        raise ValueError("Not enough observations in both treatment groups for cross-fitting.")

    propensity = np.zeros(len(frame), dtype=float)
    mu0 = np.zeros(len(frame), dtype=float)
    mu1 = np.zeros(len(frame), dtype=float)
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)

    for train_index, test_index in splitter.split(x, treatment):
        x_train, x_test = x[train_index], x[test_index]
        t_train = treatment[train_index]
        y_train = y[train_index]

        propensity_model = make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1200, C=0.8, solver="lbfgs"),
        )
        propensity_model.fit(x_train, t_train)
        propensity[test_index] = propensity_model.predict_proba(x_test)[:, 1]

        control_model = HistGradientBoostingRegressor(
            max_iter=110,
            learning_rate=0.06,
            max_leaf_nodes=15,
            l2_regularization=2.0,
            random_state=seed,
        )
        treated_model = HistGradientBoostingRegressor(
            max_iter=110,
            learning_rate=0.06,
            max_leaf_nodes=15,
            l2_regularization=2.0,
            random_state=seed + 1,
        )
        control_mask = t_train == 0
        treated_mask = t_train == 1
        control_model.fit(x_train[control_mask], y_train[control_mask])
        treated_model.fit(x_train[treated_mask], y_train[treated_mask])
        mu0[test_index] = control_model.predict(x_test)
        mu1[test_index] = treated_model.predict(x_test)

    clipped_propensity = np.clip(propensity, 0.05, 0.95)
    pseudo_outcome = (
        mu1
        - mu0
        + treatment * (y - mu1) / clipped_propensity
        - (1 - treatment) * (y - mu0) / (1 - clipped_propensity)
    )
    estimate = float(np.mean(pseudo_outcome))

    rng = np.random.default_rng(seed)
    bootstrap_means = np.empty(bootstrap_draws, dtype=float)
    for index in range(bootstrap_draws):
        sample = rng.integers(0, len(pseudo_outcome), size=len(pseudo_outcome))
        bootstrap_means[index] = np.mean(pseudo_outcome[sample])
    lower, upper = np.quantile(bootstrap_means, [0.025, 0.975])

    balance_before = {
        name: _standardised_mean_difference(x[:, index], treatment)
        for index, name in enumerate(COVARIATES)
    }
    ipw_weights = np.where(
        treatment == 1,
        1 / clipped_propensity,
        1 / (1 - clipped_propensity),
    )
    balance_after = {
        name: _standardised_mean_difference(x[:, index], treatment, ipw_weights)
        for index, name in enumerate(COVARIATES)
    }

    naive = float(y[treatment == 1].mean() - y[treatment == 0].mean())
    return {
        "estimand": "Average treatment effect (ATE)",
        "estimate": estimate,
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "naive_difference": naive,
        "propensity_min": float(propensity.min()),
        "propensity_max": float(propensity.max()),
        "share_clipped": float(np.mean(propensity != clipped_propensity)),
        "smd_before": balance_before,
        "smd_after_ipw": balance_after,
        "max_abs_smd_before": float(max(balance_before.values())),
        "max_abs_smd_after_ipw": float(max(balance_after.values())),
        "sample_size": int(len(frame)),
        "treated_count": int(treatment.sum()),
        "control_count": int((1 - treatment).sum()),
        "pseudo_outcomes": pseudo_outcome,
    }
