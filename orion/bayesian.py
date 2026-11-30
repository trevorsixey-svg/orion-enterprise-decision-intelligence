"""Conjugate Beta-Binomial Bayesian conversion-rate comparison."""

import numpy as np
from scipy.stats import beta


def compare_conversion_rates(
    conversions_a: int,
    trials_a: int,
    conversions_b: int,
    trials_b: int,
    prior_alpha: float = 1.0,
    prior_beta: float = 1.0,
    draws: int = 50_000,
    seed: int = 42,
) -> dict:
    """Compare two conversion rates under independent Beta-Binomial posteriors."""
    if trials_a <= 0 or trials_b <= 0:
        raise ValueError("Trial counts must be positive.")
    if not 0 <= conversions_a <= trials_a or not 0 <= conversions_b <= trials_b:
        raise ValueError("Conversions must be between zero and the corresponding trial count.")
    if prior_alpha <= 0 or prior_beta <= 0:
        raise ValueError("Beta prior parameters must be positive.")
    if draws < 1000:
        raise ValueError("At least 1,000 posterior draws are required.")

    alpha_a = prior_alpha + conversions_a
    beta_a = prior_beta + trials_a - conversions_a
    alpha_b = prior_alpha + conversions_b
    beta_b = prior_beta + trials_b - conversions_b
    rng = np.random.default_rng(seed)
    posterior_a = rng.beta(alpha_a, beta_a, size=draws)
    posterior_b = rng.beta(alpha_b, beta_b, size=draws)
    difference = posterior_b - posterior_a
    mean_a = float(beta.mean(alpha_a, beta_a))
    mean_b = float(beta.mean(alpha_b, beta_b))
    lower, upper = np.quantile(difference, [0.025, 0.975])

    return {
        "posterior_mean_a": mean_a,
        "posterior_mean_b": mean_b,
        "posterior_difference": float(np.mean(difference)),
        "difference_ci_lower": float(lower),
        "difference_ci_upper": float(upper),
        "probability_b_better": float(np.mean(posterior_b > posterior_a)),
        "relative_lift_percent": float((mean_b - mean_a) / max(mean_a, 1e-12) * 100),
        "prior": {"alpha": prior_alpha, "beta": prior_beta},
        "draws": int(draws),
    }
