import pytest

from orion.bayesian import compare_conversion_rates
from orion.governance import GovernanceStore
from orion.optimisation import optimise_budget
from orion.scenarios import simulate_scenario
from orion.storage import DecisionStore


@pytest.mark.parametrize(
    "parameters",
    [
        {"base_monthly_revenue": 0},
        {"fixed_monthly_cost": -1},
        {"gross_margin": 0.9},
        {"monthly_growth_rate": 0.2},
        {"marketing_lift": -0.2},
        {"months": 37},
        {"simulations": 499},
    ],
)
def test_scenario_simulator_rejects_invalid_assumptions(parameters):
    with pytest.raises(ValueError):
        simulate_scenario(**parameters)


def test_optimisation_rejects_invalid_budget_and_empty_channels():
    with pytest.raises(ValueError, match="Budget must be positive"):
        optimise_budget(budget=0)
    with pytest.raises(ValueError, match="At least one"):
        optimise_budget(budget=1000, channels=[])


def test_optimisation_rejects_invalid_channel_returns_and_bounds():
    with pytest.raises(ValueError, match="Marginal returns"):
        optimise_budget(
            budget=1000,
            channels=[{"channel": "A", "marginal_return": 0, "min_share": 0, "max_share": 1}],
        )
    with pytest.raises(ValueError, match="share bounds"):
        optimise_budget(
            budget=1000,
            channels=[{"channel": "A", "marginal_return": 2, "min_share": 0.8, "max_share": 0.2}],
        )
    with pytest.raises(ValueError, match="exceed"):
        optimise_budget(
            budget=1000,
            channels=[
                {"channel": "A", "marginal_return": 2, "min_share": 0.7, "max_share": 1},
                {"channel": "B", "marginal_return": 2, "min_share": 0.7, "max_share": 1},
            ],
        )


def test_bayesian_comparison_rejects_invalid_priors_and_draw_counts():
    with pytest.raises(ValueError, match="prior"):
        compare_conversion_rates(1, 10, 2, 10, prior_alpha=0)
    with pytest.raises(ValueError, match="draws"):
        compare_conversion_rates(1, 10, 2, 10, draws=999)


def test_governance_listing_rejects_unknown_status(tmp_path):
    database = tmp_path / "governance-validation.sqlite"
    DecisionStore(database)
    store = GovernanceStore(database)
    with pytest.raises(ValueError, match="Unknown governance status"):
        store.list_records(status="awaiting-approval")
