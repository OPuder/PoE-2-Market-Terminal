"""Evidence-based farm run economics from manually recorded outcomes.

This module deliberately does not infer drop rates. It calculates realized sample
economics only when all reward values are supplied and labels their price basis.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FarmRewardInput(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    quantity: float = Field(ge=0, le=1_000_000_000, allow_inf_nan=False)
    unit_value_divine: float | None = Field(
        default=None,
        ge=0,
        le=1_000_000_000,
        allow_inf_nan=False,
    )
    value_basis: str = Field(
        default="unknown",
        pattern="^(listing|completed_trade|manual_estimate|unknown)$",
    )
    source_note: str = Field(default="", max_length=160)


class FarmRunEconomicsRequest(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    activity_name: str = Field(min_length=1, max_length=120)
    league: str = Field(min_length=1, max_length=120)
    runs_completed: int = Field(ge=1, le=1_000_000)
    duration_minutes: float | None = Field(default=None, gt=0, le=10_000_000, allow_inf_nan=False)
    entry_cost_per_run_divine: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    additional_cost_total_divine: float = Field(
        default=0,
        ge=0,
        le=1_000_000_000,
        allow_inf_nan=False,
    )
    rewards: list[FarmRewardInput] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def unique_reward_names(self):
        names = [reward.name.casefold() for reward in self.rewards]
        if len(names) != len(set(names)):
            raise ValueError("Reward names must be unique within one sample.")
        return self


def calculate_farm_run_economics(request: FarmRunEconomicsRequest) -> dict[str, object]:
    """Summarize a real run sample; never extrapolate sample drops into drop odds."""
    total_cost = (
        request.runs_completed * request.entry_cost_per_run_divine
        + request.additional_cost_total_divine
    )
    known_revenue = sum(
        reward.quantity * reward.unit_value_divine
        for reward in request.rewards
        if reward.unit_value_divine is not None
    )
    unpriced = [
        reward.name
        for reward in request.rewards
        if reward.quantity > 0 and reward.unit_value_divine is None
    ]
    fully_priced = not unpriced
    revenue = known_revenue if fully_priced else None
    net = revenue - total_cost if revenue is not None else None
    roi = net / total_cost * 100 if net is not None and total_cost > 0 else None
    seconds_basis = "observed_sample"
    return {
        "activity_name": request.activity_name,
        "league": request.league,
        "runs_completed": request.runs_completed,
        "duration_minutes": request.duration_minutes,
        "total_cost_divine": round(total_cost, 6),
        "known_reward_value_divine": round(known_revenue, 6),
        "total_reward_value_divine": round(revenue, 6) if revenue is not None else None,
        "unpriced_rewards": unpriced,
        "valuation_complete": fully_priced,
        "net_result_divine": round(net, 6) if net is not None else None,
        "roi_pct": round(roi, 3) if roi is not None else None,
        "cost_per_run_divine": round(total_cost / request.runs_completed, 6),
        "known_reward_value_per_run_divine": round(known_revenue / request.runs_completed, 6),
        "net_per_run_divine": round(net / request.runs_completed, 6) if net is not None else None,
        "net_per_hour_divine": (
            round(net / (request.duration_minutes / 60), 6)
            if net is not None and request.duration_minutes is not None
            else None
        ),
        "reward_rows": [
            {
                "name": reward.name,
                "quantity": reward.quantity,
                "unit_value_divine": reward.unit_value_divine,
                "total_value_divine": (
                    round(reward.quantity * reward.unit_value_divine, 6)
                    if reward.unit_value_divine is not None
                    else None
                ),
                "value_basis": reward.value_basis,
                "source_note": reward.source_note,
            }
            for reward in request.rewards
        ],
        "price_basis_warning": (
            "Listing values are asking prices, not completed sales. Manual estimates are unverified. "
            "Only completed-trade evidence represents historical sales, not guaranteed future proceeds."
        ),
        "limitations": [
            "This is the measured sample you entered, not a forecast of future runs.",
            "No drop rates, reward probabilities, or future yields are inferred.",
            "Unpriced rewards are excluded from the known subtotal; net result stays unavailable until every non-zero reward is valued.",
            "Divine-equivalent values are user-entered and are not automatically refreshed from the market.",
        ],
        "sample_basis": seconds_basis,
        "automatic_farming_or_trading": False,
    }
