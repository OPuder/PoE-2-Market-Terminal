"""Historical price-deviation scanner based on repeated observations."""

from __future__ import annotations

from collections import defaultdict
from statistics import median

from .market import MarketObservation

SUPPORTED_KINDS = {"listing", "completed_trade"}


def scan_price_deviations(
    observations: list[MarketObservation],
    *,
    min_deviation_pct: float = 15.0,
    min_history: int = 3,
    limit: int = 100,
) -> list[dict[str, object]]:
    """Compare the latest quote with prior median in the same league and price kind."""
    if not 0 <= min_deviation_pct <= 90:
        raise ValueError("min_deviation_pct must be between 0 and 90")
    if not 2 <= min_history <= 100:
        raise ValueError("min_history must be between 2 and 100")
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")

    grouped: dict[
        tuple[str, str, str], list[tuple[MarketObservation, float]]
    ] = defaultdict(list)
    for observation in observations:
        if observation.price_kind.value not in SUPPORTED_KINDS:
            continue
        value = observation.normalized_divine()
        if value is None or value <= 0:
            continue
        key = (
            observation.league.casefold(),
            observation.item_name.casefold(),
            observation.price_kind.value,
        )
        grouped[key].append((observation, value))

    opportunities: list[dict[str, object]] = []
    for history in grouped.values():
        history.sort(key=lambda entry: entry[0].observed_at, reverse=True)
        if len(history) < min_history + 1:
            continue
        latest, current_price = history[0]
        prior_values = [value for _, value in history[1:]]
        baseline = float(median(prior_values))
        if baseline <= 0:
            continue
        deviation_pct = (current_price - baseline) / baseline * 100
        if abs(deviation_pct) < min_deviation_pct:
            continue
        if len(prior_values) >= 13:
            confidence = "high"
        elif len(prior_values) >= 6:
            confidence = "medium"
        else:
            confidence = "low"
        opportunities.append(
            {
                "item_name": latest.item_name,
                "category": latest.category.value,
                "league": latest.league,
                "price_kind": latest.price_kind.value,
                "current_price_divine": current_price,
                "historical_median_divine": baseline,
                "deviation_pct": deviation_pct,
                "discount_pct": max(0.0, -deviation_pct),
                "history_samples": len(prior_values),
                "confidence": confidence,
                "source": latest.source,
                "observed_at": latest.observed_at.isoformat(),
                "signal": "below_baseline" if deviation_pct < 0 else "above_baseline",
            }
        )

    opportunities.sort(
        key=lambda item: (
            item["signal"] != "below_baseline",
            -float(item["discount_pct"]),
            -abs(float(item["deviation_pct"])),
        )
    )
    return opportunities[:limit]
