"""Validated API request schemas."""

from pydantic import BaseModel, Field, model_validator


class ScenarioRequest(BaseModel):
    base_monthly_revenue: float = Field(default=250_000, gt=0)
    gross_margin: float = Field(default=0.34, ge=0.05, le=0.85)
    fixed_monthly_cost: float = Field(default=120_000, ge=0)
    monthly_growth_rate: float = Field(default=0.012, ge=-0.15, le=0.15)
    marketing_lift: float = Field(default=0.003, ge=-0.10, le=0.10)
    months: int = Field(default=12, ge=1, le=36)
    simulations: int = Field(default=5000, ge=500, le=50_000)
    seed: int = Field(default=42, ge=0)


class ScenarioVariant(ScenarioRequest):
    name: str = Field(min_length=2, max_length=48)


class ScenarioComparisonRequest(BaseModel):
    scenarios: list[ScenarioVariant] = Field(min_length=2, max_length=5)


class ChannelConstraint(BaseModel):
    channel: str = Field(min_length=2, max_length=60)
    marginal_return: float = Field(gt=0, le=20)
    min_share: float = Field(ge=0, le=1)
    max_share: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_share_range(self):
        if self.min_share > self.max_share:
            raise ValueError("Channel minimum share cannot exceed maximum share.")
        return self


class OptimisationRequest(BaseModel):
    budget: float = Field(default=500_000, gt=0, le=100_000_000)
    channels: list[ChannelConstraint] | None = Field(default=None, min_length=1, max_length=12)


class BayesianRequest(BaseModel):
    conversions_a: int = Field(ge=0)
    trials_a: int = Field(gt=0)
    conversions_b: int = Field(ge=0)
    trials_b: int = Field(gt=0)
    prior_alpha: float = Field(default=1.0, gt=0)
    prior_beta: float = Field(default=1.0, gt=0)
    draws: int = Field(default=50000, ge=1000, le=250000)
    seed: int = Field(default=42, ge=0)
