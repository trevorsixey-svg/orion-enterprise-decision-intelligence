"""Monte Carlo financial and operating scenario simulation."""

import numpy as np
import pandas as pd


def simulate_scenario(
    base_monthly_revenue: float = 250_000,
    gross_margin: float = 0.34,
    fixed_monthly_cost: float = 120_000,
    monthly_growth_rate: float = 0.012,
    marketing_lift: float = 0.003,
    months: int = 12,
    simulations: int = 5000,
    seed: int = 42,
) -> dict:
    """Simulate revenue and operating profit under uncertain monthly assumptions."""
    if base_monthly_revenue <= 0 or fixed_monthly_cost < 0:
        raise ValueError("Revenue must be positive and fixed costs cannot be negative.")
    if not 0.05 <= gross_margin <= 0.85:
        raise ValueError("gross_margin must be between 0.05 and 0.85.")
    if not -0.15 <= monthly_growth_rate <= 0.15:
        raise ValueError("monthly_growth_rate must be between -0.15 and 0.15.")
    if not -0.10 <= marketing_lift <= 0.10:
        raise ValueError("marketing_lift must be between -0.10 and 0.10.")
    if not 1 <= months <= 36:
        raise ValueError("months must be between 1 and 36.")
    if simulations < 500:
        raise ValueError("At least 500 simulations are required.")

    rng = np.random.default_rng(seed)
    growth_draws = rng.normal(monthly_growth_rate, 0.008, size=(simulations, months))
    lift_draws = rng.normal(marketing_lift, 0.004, size=(simulations, months))
    margin_draws = np.clip(rng.normal(gross_margin, 0.018, size=(simulations, 1)), 0.05, 0.85)
    cost_inflation = rng.normal(0.002, 0.002, size=(simulations, months))

    revenue = base_monthly_revenue * np.cumprod(1 + growth_draws + lift_draws, axis=1)
    costs = fixed_monthly_cost * np.cumprod(1 + cost_inflation, axis=1)
    profit = revenue * margin_draws - costs

    periods = np.arange(1, months + 1)
    summary = pd.DataFrame(
        {
            "month": periods,
            "revenue_p10": np.quantile(revenue, 0.10, axis=0),
            "revenue_median": np.quantile(revenue, 0.50, axis=0),
            "revenue_p90": np.quantile(revenue, 0.90, axis=0),
            "profit_p10": np.quantile(profit, 0.10, axis=0),
            "profit_median": np.quantile(profit, 0.50, axis=0),
            "profit_p90": np.quantile(profit, 0.90, axis=0),
        }
    )
    cumulative_profit = profit.sum(axis=1)
    cumulative_revenue = revenue.sum(axis=1)
    return {
        "summary": summary.round(2),
        "totals": {
            "revenue_p10": float(np.quantile(cumulative_revenue, 0.10)),
            "revenue_median": float(np.quantile(cumulative_revenue, 0.50)),
            "revenue_p90": float(np.quantile(cumulative_revenue, 0.90)),
            "profit_p10": float(np.quantile(cumulative_profit, 0.10)),
            "profit_median": float(np.quantile(cumulative_profit, 0.50)),
            "profit_p90": float(np.quantile(cumulative_profit, 0.90)),
            "probability_positive_profit": float(np.mean(cumulative_profit > 0)),
        },
        "assumptions": {
            "base_monthly_revenue": base_monthly_revenue,
            "gross_margin": gross_margin,
            "fixed_monthly_cost": fixed_monthly_cost,
            "monthly_growth_rate": monthly_growth_rate,
            "marketing_lift": marketing_lift,
            "months": months,
            "simulations": simulations,
            "seed": seed,
        },
    }
