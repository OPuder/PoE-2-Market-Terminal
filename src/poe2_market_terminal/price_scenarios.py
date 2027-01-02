"""Empirical historical price-movement scenarios; never a forward forecast."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from statistics import median

from .market import MarketObservation


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def summarize_price_scenarios(
    observations: list[MarketObservation],
    *,
    league: str,
    max_age_hours: int = 168,
    min_samples: int = 6,
    limit: int = 50,
    now: datetime | None = None,
) -> dict[str, object]:
    """Summarize observed consecutive changes by exact identity and evidence type.

    Quantiles describe the empirical distribution of adjacent stored observations.
    They are not projected returns and do not imply a future time horizon.
    """
    if not league.strip():
        raise ValueError("league is required")
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 4 <= min_samples <= 200:
        raise ValueError("min_samples must be between 4 and 200")
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")

    current = _utc(now or datetime.now(UTC))
    cutoff = current - timedelta(hours=max_age_hours)
    grouped: dict[tuple[str, str, str, str, str], list[MarketObservation]] = defaultdict(list)
    for item in observations:
        if item.league.casefold() != league.casefold():
            continue
        if not math.isfinite(item.price_amount) or item.price_amount <= 0:
            continue
        if not item.price_currency.strip():
            continue
        observed = _utc(item.observed_at)
        if observed < cutoff or observed > current + timedelta(minutes=5):
            continue
        key = (
            item.category.value,
            item.item_name.casefold(),
            item.source.casefold(),
            item.price_currency.casefold(),
            item.price_kind.value,
        )
        grouped[key].append(item)

    scenarios: list[dict[str, object]] = []
    for history in grouped.values():
        history.sort(key=lambda item: _utc(item.observed_at))
        # Multiple rows at the same timestamp do not constitute a price movement.
        distinct: list[MarketObservation] = []
        for item in history:
            if distinct and _utc(distinct[-1].observed_at) == _utc(item.observed_at):
                distinct[-1] = item
            else:
                distinct.append(item)
        if len(distinct) < min_samples:
            continue
        changes = [
            (float(right.price_amount) / float(left.price_amount) - 1) * 100
            for left, right in pairwise(distinct)
            if float(left.price_amount) > 0
        ]
        if len(changes) < min_samples - 1 or not all(math.isfinite(value) for value in changes):
            continue
        latest = distinct[-1]
        span_hours = max(
            0.0, (_utc(latest.observed_at) - _utc(distinct[0].observed_at)).total_seconds() / 3600
        )
        scenarios.append(
            {
                "item_name": latest.item_name,
                "category": latest.category.value,
                "source": latest.source,
                "league": latest.league,
                "price_kind": latest.price_kind.value,
                "quote_currency": latest.price_currency,
                "latest_price": float(latest.price_amount),
                "observations": len(distinct),
                "change_intervals": len(changes),
                "history_span_hours": span_hours,
                "median_change_pct": median(changes),
                "p10_change_pct": _quantile(changes, 0.10),
                "p25_change_pct": _quantile(changes, 0.25),
                "p75_change_pct": _quantile(changes, 0.75),
                "p90_change_pct": _quantile(changes, 0.90),
                "worst_observed_change_pct": min(changes),
                "best_observed_change_pct": max(changes),
                "observed_at": latest.observed_at.isoformat(),
                "age_hours": max(0.0, (current - _utc(latest.observed_at)).total_seconds() / 3600),
                "scenario_basis": "Empirical adjacent-observation percentage changes; intervals are irregular and not time-normalized.",
            }
        )

    scenarios.sort(
        key=lambda row: (
            -int(row["change_intervals"]),
            -float(row["history_span_hours"]),
            str(row["item_name"]).casefold(),
        )
    )
    selected = scenarios[:limit]
    return {
        "league": league,
        "scenario_count": len(selected),
        "eligible_series": len(scenarios),
        "minimum_observations": min_samples,
        "max_age_hours": max_age_hours,
        "scenarios": selected,
        "method": "Each series is isolated by category, item, source, quote currency, league and price kind. Quantiles summarize observed adjacent price changes only.",
        "limitations": [
            "These are historical empirical ranges, not forecasts or probabilities of future outcomes.",
            "Observation intervals may be irregular; changes are not normalized to a fixed time horizon.",
            "Listing, completed-trade and estimate series are never mixed.",
            "Sparse or stale series are excluded; aggregate feed listings do not establish executable liquidity.",
        ],
    }
