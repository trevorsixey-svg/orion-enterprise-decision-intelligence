"""Deterministic synthetic enterprise data generators."""

import numpy as np
import pandas as pd
from scipy.special import expit


def generate_enterprise_data(n: int = 4000, seed: int = 42) -> pd.DataFrame:
    """Generate customer-level observational data with a known simulated treatment effect.

    The simulation truth is stored in DataFrame.attrs for evaluation only. It is not
    included as a column and is never used as a model feature.
    """
    if n < 300:
        raise ValueError("n must be at least 300 to support stable demonstration analyses.")

    rng = np.random.default_rng(seed)
    age = rng.integers(21, 71, size=n)
    tenure = rng.integers(1, 97, size=n)
    spend = np.clip(rng.normal(155, 48, size=n), 25, 420)
    support = np.clip(rng.poisson(1.6, size=n), 0, 10)
    engagement = np.clip(rng.normal(62, 17, size=n), 0, 100)
    discount = rng.binomial(1, expit(-0.4 + 0.018 * support - 0.008 * (spend - 150)))

    treatment_probability = expit(
        -0.85
        + 0.012 * (engagement - 50)
        + 0.0035 * (spend - 150)
        + 0.009 * (tenure - 36)
        - 0.12 * support
        + 0.22 * discount
    )
    treatment_probability = np.clip(treatment_probability, 0.08, 0.92)
    treatment = rng.binomial(1, treatment_probability)

    individual_effect = 45 + 0.34 * engagement + 0.075 * spend - 1.4 * support
    baseline_profit = (
        115
        + 1.35 * spend
        + 2.6 * tenure
        + 1.15 * engagement
        - 11.5 * support
        - 17 * discount
        + 0.45 * age
    )
    profit = baseline_profit + treatment * individual_effect + rng.normal(0, 62, size=n)

    churn_probability = expit(
        1.05
        - 0.019 * tenure
        + 0.058 * support
        - 0.027 * engagement
        + 0.34 * discount
        - 0.23 * treatment
        + 0.0015 * (155 - spend)
    )
    churn = rng.binomial(1, churn_probability)

    frame = pd.DataFrame(
        {
            "customer_id": [f"CUST-{index:06d}" for index in range(1, n + 1)],
            "age": age,
            "tenure_months": tenure,
            "monthly_spend": spend.round(2),
            "support_tickets": support,
            "engagement_score": engagement.round(2),
            "discount_exposure": discount,
            "campaign_treatment": treatment,
            "profit_12m": profit.round(2),
            "churn": churn,
        }
    )
    frame.attrs["simulation_truth"] = {
        "true_ate": float(individual_effect.mean()),
        "sample_size": int(n),
        "seed": int(seed),
        "treatment_prevalence": float(treatment.mean()),
    }
    return frame


def generate_monthly_revenue(periods: int = 72, seed: int = 42) -> pd.DataFrame:
    """Generate monthly synthetic revenue with trend, seasonality and noise."""
    if periods < 36:
        raise ValueError("At least 36 monthly observations are required.")

    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-01", periods=periods, freq="MS")
    index = np.arange(periods)
    month = dates.month.to_numpy()
    trend = 185_000 * (1 + 0.0065) ** index
    seasonality = 1 + 0.095 * np.sin(2 * np.pi * (month - 1) / 12) + 0.035 * np.cos(
        2 * np.pi * (month - 1) / 6
    )
    shock = rng.normal(0, 0.035, size=periods)
    revenue = np.maximum(25_000, trend * seasonality * (1 + shock))
    return pd.DataFrame(
        {
            "date": dates,
            "revenue": revenue.round(2),
            "orders": np.maximum(100, (revenue / rng.normal(185, 8, periods))).round().astype(int),
        }
    )
