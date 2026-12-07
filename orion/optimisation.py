"""Budget allocation through constrained linear programming."""

import numpy as np
import pandas as pd
from scipy.optimize import linprog

DEFAULT_CHANNELS = [
    {"channel": "Paid Search", "marginal_return": 2.55, "min_share": 0.05, "max_share": 0.35},
    {"channel": "Lifecycle CRM", "marginal_return": 2.25, "min_share": 0.05, "max_share": 0.30},
    {"channel": "Partnerships", "marginal_return": 1.95, "min_share": 0.03, "max_share": 0.25},
    {"channel": "Content & SEO", "marginal_return": 1.62, "min_share": 0.02, "max_share": 0.20},
]


def optimise_budget(budget: float = 500_000, channels: list[dict] | None = None) -> dict:
    """Maximise expected incremental contribution under budget and share constraints."""
    if budget <= 0:
        raise ValueError("Budget must be positive.")
    options = DEFAULT_CHANNELS if channels is None else channels
    if not options:
        raise ValueError("At least one allocation channel is required.")

    names = [item["channel"] for item in options]
    returns = np.asarray([float(item["marginal_return"]) for item in options])
    lower_shares = np.asarray([float(item["min_share"]) for item in options])
    upper_shares = np.asarray([float(item["max_share"]) for item in options])
    if np.any(returns <= 0):
        raise ValueError("Marginal returns must be positive.")
    if np.any(lower_shares < 0) or np.any(upper_shares > 1) or np.any(lower_shares > upper_shares):
        raise ValueError("Channel share bounds must satisfy 0 <= minimum <= maximum <= 1.")
    if lower_shares.sum() > 1 + 1e-9:
        raise ValueError("Minimum channel allocations exceed the available budget.")

    bounds = list(zip(lower_shares * budget, upper_shares * budget, strict=True))
    result = linprog(
        c=-returns,
        A_ub=np.ones((1, len(options))),
        b_ub=np.asarray([budget]),
        bounds=bounds,
        method="highs",
    )
    if not result.success:
        raise RuntimeError(f"Optimisation failed: {result.message}")

    allocations = result.x
    frame = pd.DataFrame(
        {
            "channel": names,
            "allocation": allocations,
            "budget_share": allocations / budget,
            "marginal_return": returns,
            "expected_contribution": allocations * returns,
            "expected_net_contribution": allocations * (returns - 1),
        }
    )
    frame = frame.sort_values("allocation", ascending=False, ignore_index=True)
    total_allocated = float(allocations.sum())
    contribution = float(np.sum(allocations * returns))
    return {
        "allocation": frame.round(2),
        "budget": float(budget),
        "allocated": total_allocated,
        "unallocated": float(max(0, budget - total_allocated)),
        "expected_contribution": contribution,
        "expected_net_contribution": float(contribution - total_allocated),
        "solver_status": result.message,
        "solver": "SciPy HiGHS linear programming",
    }
