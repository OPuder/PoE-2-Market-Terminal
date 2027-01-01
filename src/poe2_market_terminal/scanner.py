"""Explainable opportunity ranking from historical market observations."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from .market import MarketObservation

SUPPORTED_KINDS = {"listing", "completed_trade"}


def scan_price_deviations(
    observations: list[MarketObservation],
    *,
    min_deviation_pct: float = 15.0,
    min_history: int = 3,
    max_age_hours: int = 72,
    limit: int = 100,
) -> list[dict[str, object]]:
    """Rank unusual quotes without claiming executable profit or arbitrage."""
    if not 0 <= min_deviation_pct <= 90:
        raise ValueError("min_deviation_pct must be between 0 and 90")
    if not 2 <= min_history <= 100:
        raise ValueError("min_history must be between 2 and 100")
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")

    now = datetime.now(UTC)
    grouped: dict[tuple[object, ...], list[tuple[MarketObservation, float]]] = defaultdict(list)
    for observation in observations:
        if observation.price_kind.value not in SUPPORTED_KINDS:
            continue
        value = observation.normalized_divine()
        if value is None or not math.isfinite(value) or value <= 0:
            continue
        observed_at = observation.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        observed_at = observed_at.astimezone(UTC)
        if observed_at > now + timedelta(minutes=5) or observed_at < now - timedelta(days=7):
            continue
        key = (
            observation.league.casefold(),
            observation.item_name.casefold(),
            (observation.item_base or "").casefold(),
            (observation.item_family or "").casefold(),
            observation.tier,
            tuple(sorted(mod.casefold() for mod in observation.mods)),
            observation.price_kind.value,
            observation.price_currency.strip().casefold(),
            (observation.exchange_type or "").casefold(),
            observation.source.casefold(),
        )
        grouped[key].append((observation, value))
    opportunities: list[dict[str, object]] = []
    for history in grouped.values():
        history.sort(
            key=lambda entry: (
                entry[0].observed_at.replace(tzinfo=UTC)
                if entry[0].observed_at.tzinfo is None
                else entry[0].observed_at.astimezone(UTC)
            ),
            reverse=True,
        )
        if len(history) < min_history + 1:
            continue
        latest, current_price = history[0]
        latest_at = latest.observed_at
        if latest_at.tzinfo is None:
            latest_at = latest_at.replace(tzinfo=UTC)
        latest_at = latest_at.astimezone(UTC)
        age_hours = max(0.0, (now - latest_at).total_seconds() / 3600)
        if age_hours > max_age_hours:
            continue
        window_start = latest_at - timedelta(days=7)
        history = [
            entry
            for entry in history
            if (
                entry[0].observed_at.replace(tzinfo=UTC)
                if entry[0].observed_at.tzinfo is None
                else entry[0].observed_at.astimezone(UTC)
            )
            >= window_start
        ]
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

        samples = len(prior_values)
        median_absolute_deviation = float(median(abs(value - baseline) for value in prior_values))
        dispersion_ratio = median_absolute_deviation / baseline
        history_score = min(30.0, 10.0 + max(0, samples - 3) * 2.0)
        observed_at = latest_at
        if age_hours <= 1:
            freshness_score = 25.0
        elif age_hours <= 6:
            freshness_score = 20.0
        elif age_hours <= 24:
            freshness_score = 14.0
        elif age_hours <= 72:
            freshness_score = 7.0
        else:
            freshness_score = 0.0

        if dispersion_ratio <= 0.10:
            stability_score = 25.0
        elif dispersion_ratio <= 0.25:
            stability_score = 18.0
        elif dispersion_ratio <= 0.50:
            stability_score = 10.0
        else:
            stability_score = 3.0
        volume = latest.volume_primary_value
        if volume is None or not math.isfinite(volume) or volume < 0:
            volume = None
            volume_score = 0.0
        else:
            volume_score = min(20.0, 5.0 + math.log10(volume + 1) * 2.5)
        quality_score = round(history_score + freshness_score + stability_score + volume_score)
        if quality_score >= 75:
            confidence = "high"
        elif quality_score >= 50:
            confidence = "medium"
        else:
            confidence = "low"
        signal = "below_baseline" if deviation_pct < 0 else "above_baseline"
        if quality_score < 65:
            action = "WATCH"
        elif signal == "below_baseline":
            action = "BUY WATCH"
        else:
            action = "SELL WATCH"
        opportunities.append(
            {
                "item_name": latest.item_name,
                "item_base": latest.item_base,
                "item_family": latest.item_family,
                "tier": latest.tier,
                "mods": latest.mods,
                "category": latest.category.value,
                "league": latest.league,
                "price_kind": latest.price_kind.value,
                "price_currency": latest.price_currency,
                "exchange_type": latest.exchange_type,
                "current_price_divine": current_price,
                "current_price_amount": latest.price_amount,
                "historical_median_divine": baseline,
                "potential_discount_divine": max(0.0, baseline - current_price),
                "deviation_pct": deviation_pct,
                "discount_pct": max(0.0, -deviation_pct),
                "history_samples": samples,
                "median_absolute_deviation_pct": dispersion_ratio * 100,
                "data_age_hours": age_hours,
                "reported_volume_primary": volume,
                "volume_currency": latest.max_volume_currency,
                "max_volume_rate": latest.max_volume_rate,
                "quality_score": quality_score,
                "confidence": confidence,
                "action": action,
                "source": latest.source,
                "observed_at": observed_at.isoformat(),
                "signal": signal,
            }
        )

    opportunities.sort(
        key=lambda item: (
            item["action"] == "WATCH",
            -float(item["quality_score"]),
            item["signal"] != "below_baseline",
            -float(item["discount_pct"]),
        )
    )
    return opportunities[:limit]
