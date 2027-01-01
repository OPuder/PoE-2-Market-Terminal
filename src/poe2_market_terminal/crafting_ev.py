"""Transparent batch crafting EV calculator using user-supplied assumptions only."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CraftingOutcome(BaseModel):
    """One mutually exclusive outcome in a user-defined roll distribution."""

    model_config = ConfigDict(frozen=True)

    label: str = Field(min_length=1, max_length=80)
    probability_pct: float = Field(ge=0, le=100)
    expected_sale_divine: float = Field(ge=0, le=1_000_000_000)
    is_valuable_hit: bool = False


class CraftingEVRequest(BaseModel):
    """Inputs for one exact item-family/base/tier batch scenario."""

    model_config = ConfigDict(frozen=True)

    item_family: str = Field(pattern="^(tablet|waystone)$")
    item_base: str = Field(min_length=1, max_length=160)
    tier: int = Field(ge=1, le=20)
    target_mod_combo: str | None = Field(default=None, max_length=500)
    target_mods: list[str] = Field(default_factory=list, max_length=12)
    batch_size: int = Field(ge=1, le=100_000)
    base_cost_divine: float = Field(ge=0, le=1_000_000_000)
    crafting_cost_divine: float = Field(ge=0, le=1_000_000_000)
    target_profit_per_item_divine: float = Field(default=0, ge=0, le=1_000_000_000)
    probability_source: str = Field(default="Manual assumption", min_length=1, max_length=120)
    outcomes: list[CraftingOutcome] = Field(min_length=2, max_length=10)

    @model_validator(mode="after")
    def validate_probability_distribution(self) -> CraftingEVRequest:
        total = sum(outcome.probability_pct for outcome in self.outcomes)
        if abs(total - 100.0) > 0.01:
            raise ValueError(f"Outcome probabilities must add up to 100% (currently {total:g}%).")
        if not any(outcome.probability_pct > 0 for outcome in self.outcomes):
            raise ValueError("At least one outcome must have a non-zero probability.")
        return self


def calculate_crafting_ev(request: CraftingEVRequest) -> dict[str, object]:
    """Calculate batch economics without inventing affix odds or sale prices."""
    unit_cost = request.base_cost_divine + request.crafting_cost_divine
    batch_cost = unit_cost * request.batch_size
    expected_sale = sum(
        outcome.probability_pct / 100.0 * outcome.expected_sale_divine
        for outcome in request.outcomes
    )
    expected_profit = expected_sale - unit_cost
    expected_batch_profit = expected_profit * request.batch_size
    hit_probability = sum(
        outcome.probability_pct for outcome in request.outcomes if outcome.is_valuable_hit
    )
    loss_probability = sum(
        outcome.probability_pct
        for outcome in request.outcomes
        if outcome.expected_sale_divine < unit_cost
    )
    target_probability = sum(
        outcome.probability_pct
        for outcome in request.outcomes
        if outcome.expected_sale_divine >= unit_cost + request.target_profit_per_item_divine
    )

    hit_outcomes = [outcome for outcome in request.outcomes if outcome.is_valuable_hit]
    miss_outcomes = [outcome for outcome in request.outcomes if not outcome.is_valuable_hit]
    hit_weight = sum(outcome.probability_pct for outcome in hit_outcomes)
    miss_weight = sum(outcome.probability_pct for outcome in miss_outcomes)
    break_even_hit_probability: float | None = None
    if hit_weight > 0 and miss_weight > 0:
        hit_mean = (
            sum(outcome.probability_pct * outcome.expected_sale_divine for outcome in hit_outcomes)
            / hit_weight
        )
        miss_mean = (
            sum(outcome.probability_pct * outcome.expected_sale_divine for outcome in miss_outcomes)
            / miss_weight
        )
        if hit_mean > miss_mean:
            break_even_hit_probability = (unit_cost - miss_mean) / (hit_mean - miss_mean) * 100.0

    active_outcomes = [outcome for outcome in request.outcomes if outcome.probability_pct > 0]
    ordered = sorted(active_outcomes, key=lambda outcome: outcome.expected_sale_divine)
    roi = expected_profit / unit_cost * 100.0 if unit_cost > 0 else None
    return {
        "item_family": request.item_family,
        "item_base": request.item_base,
        "tier": request.tier,
        "target_mod_combo": request.target_mod_combo,
        "batch_size": request.batch_size,
        "unit_cost_divine": round(unit_cost, 6),
        "batch_cost_divine": round(batch_cost, 6),
        "expected_sale_per_item_divine": round(expected_sale, 6),
        "expected_gross_batch_sale_divine": round(expected_sale * request.batch_size, 6),
        "expected_net_profit_per_item_divine": round(expected_profit, 6),
        "expected_net_profit_batch_divine": round(expected_batch_profit, 6),
        "roi_pct": round(roi, 3) if roi is not None else None,
        "probability_of_loss_pct": round(loss_probability, 3),
        "probability_of_target_profit_pct": round(target_probability, 3),
        "valuable_hit_probability_pct": round(hit_probability, 3),
        "expected_valuable_hits": round(request.batch_size * hit_probability / 100.0, 3),
        "break_even_hit_probability_pct": (
            round(break_even_hit_probability, 3) if break_even_hit_probability is not None else None
        ),
        "downside_outcome": {
            "label": ordered[0].label,
            "sale_divine": ordered[0].expected_sale_divine,
            "net_per_item_divine": round(ordered[0].expected_sale_divine - unit_cost, 6),
        },
        "upside_outcome": {
            "label": ordered[-1].label,
            "sale_divine": ordered[-1].expected_sale_divine,
            "net_per_item_divine": round(ordered[-1].expected_sale_divine - unit_cost, 6),
        },
        "outcomes": [
            {
                "label": outcome.label,
                "probability_pct": outcome.probability_pct,
                "expected_sale_divine": outcome.expected_sale_divine,
                "net_per_item_divine": round(outcome.expected_sale_divine - unit_cost, 6),
                "is_valuable_hit": outcome.is_valuable_hit,
            }
            for outcome in request.outcomes
        ],
        "probability_source": request.probability_source,
        "data_basis": (
            "All probabilities and expected realizable sale prices are user-supplied assumptions. "
            "They are not official game roll odds or guaranteed sale prices."
        ),
        "listing_price_warning": (
            "Use expected realizable sale prices, not the highest active listing. "
            "Listings are asking prices and do not guarantee a completed sale."
        ),
        "automatic_trading": False,
    }
