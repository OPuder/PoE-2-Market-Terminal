"""Evidence-based farm run economics from manually recorded outcomes.

This module deliberately does not infer drop rates. It calculates realized sample
economics only when all reward values are supplied and labels their price basis.
"""

from __future__ import annotations

import math
from statistics import mean, median, stdev
from typing import Any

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


def summarize_farm_research_history(
    samples: list[dict[str, Any]],
    *,
    minimum_samples: int = 5,
) -> list[dict[str, object]]:
    """Summarize repeated, fully priced batch samples without forecasting future drops.

    Each saved record is one independent batch-level observation. The confidence
    interval describes the mean of those recorded batch means, not individual
    runs, future yield, or the probability of receiving a reward.
    """
    if minimum_samples < 2:
        raise ValueError("minimum_samples must be at least 2")

    groups: dict[tuple[str, str, tuple[tuple[str, str], ...]], dict[str, Any]] = {}
    for sample in samples:
        request = sample.get("request")
        result = sample.get("result")
        if not isinstance(request, dict) or not isinstance(result, dict):
            continue
        activity = str(request.get("activity_name") or "").strip()
        league = str(request.get("league") or "").strip()
        if not activity or not league:
            continue
        reward_rows = result.get("reward_rows")
        if not isinstance(reward_rows, list):
            reward_rows = request.get("rewards", [])
        basis_by_reward = {}
        for reward in reward_rows:
            if not isinstance(reward, dict):
                continue
            name = str(reward.get("name") or "").strip()
            quantity = reward.get("quantity", 0)
            basis = str(reward.get("value_basis") or "unknown").strip().casefold()
            if (
                name
                and isinstance(quantity, (int, float))
                and not isinstance(quantity, bool)
                and math.isfinite(float(quantity))
                and quantity > 0
            ):
                basis_by_reward[name.casefold()] = (name, basis)
        basis_signature = tuple(
            sorted((name.casefold(), basis) for name, basis in basis_by_reward.values())
        )
        key = (activity.casefold(), league.casefold(), basis_signature)
        group = groups.setdefault(
            key,
            {
                "activity_name": activity,
                "league": league,
                "valuation_basis": [
                    {"reward_name": name, "value_basis": basis}
                    for name, basis in sorted(
                        basis_by_reward.values(), key=lambda item: item[0].casefold()
                    )
                ],
                "sample_count": 0,
                "priced_values": [],
                "priced_runs": 0,
                "unpriced_sample_count": 0,
                "total_runs_recorded": 0,
            },
        )
        group["sample_count"] += 1
        runs = request.get("runs_completed")
        if isinstance(runs, int) and not isinstance(runs, bool) and runs > 0:
            group["total_runs_recorded"] += runs
        value = result.get("net_per_run_divine")
        complete = result.get("valuation_complete") is True
        if (
            complete
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        ):
            group["priced_values"].append(float(value))
            if isinstance(runs, int) and not isinstance(runs, bool) and runs > 0:
                group["priced_runs"] += runs
        else:
            group["unpriced_sample_count"] += 1

    t_critical_95 = {
        4: 2.776,
        5: 2.571,
        6: 2.447,
        7: 2.365,
        8: 2.306,
        9: 2.262,
        10: 2.228,
        11: 2.201,
        12: 2.179,
        13: 2.160,
        14: 2.145,
        15: 2.131,
        16: 2.120,
        17: 2.110,
        18: 2.101,
        19: 2.093,
        20: 2.086,
        21: 2.080,
        22: 2.074,
        23: 2.069,
        24: 2.064,
        25: 2.060,
        26: 2.056,
        27: 2.052,
        28: 2.048,
        29: 2.045,
    }
    summaries: list[dict[str, object]] = []
    for group in groups.values():
        values = group["priced_values"]
        count = len(values)
        average = mean(values) if values else None
        spread = stdev(values) if count >= 2 else None
        interval = None
        if count >= minimum_samples and spread is not None and average is not None:
            degrees_of_freedom = count - 1
            fallback_critical = (
                2.042
                if degrees_of_freedom < 40
                else 2.021
                if degrees_of_freedom < 60
                else 2.000
                if degrees_of_freedom < 120
                else 1.980
            )
            critical = t_critical_95.get(degrees_of_freedom, fallback_critical)
            margin = critical * spread / math.sqrt(count)
            interval = {
                "lower": round(average - margin, 6),
                "upper": round(average + margin, 6),
                "confidence_level": 0.95,
                "method": "Student t interval across saved batch means",
            }
        summaries.append(
            {
                "activity_name": group["activity_name"],
                "league": group["league"],
                "valuation_basis": (
                    ", ".join(
                        "{}: {}".format(row["reward_name"], row["value_basis"])
                        for row in group["valuation_basis"]
                    )
                    if group["valuation_basis"]
                    else "No non-zero reward valuation basis recorded"
                ),
                "sample_count": group["sample_count"],
                "priced_sample_count": count,
                "unpriced_sample_count": group["unpriced_sample_count"],
                "total_runs_recorded": group["total_runs_recorded"],
                "priced_runs": group["priced_runs"],
                "mean_net_per_run_divine": round(average, 6) if average is not None else None,
                "median_net_per_run_divine": round(median(values), 6) if values else None,
                "min_net_per_run_divine": round(min(values), 6) if values else None,
                "max_net_per_run_divine": round(max(values), 6) if values else None,
                "sample_standard_deviation": round(spread, 6) if spread is not None else None,
                "confidence_interval_95": interval,
                "status": (
                    "sufficient_repeated_samples"
                    if interval is not None
                    else "insufficient_samples"
                ),
                "interpretation": (
                    "Interval describes the mean of saved, fully priced batch results only. "
                    "It is not a forecast, drop-rate estimate, or guarantee for future runs."
                ),
            }
        )
    return sorted(
        summaries,
        key=lambda item: (
            str(item["activity_name"]).casefold(),
            str(item["league"]).casefold(),
            str(item["valuation_basis"]).casefold(),
        ),
    )
