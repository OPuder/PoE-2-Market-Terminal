"""Evidence-based exchange-market momentum signals from stored snapshots."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from .market import MarketCategory, MarketObservation, PriceKind


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def scan_currency_pulse(
    observations: list[MarketObservation],
    *,
    league: str,
    min_change_pct: float = 8.0,
    min_samples: int = 4,
    max_age_hours: int = 36,
    limit: int = 30,
    now: datetime | None = None,
) -> list[dict[str, object]]:
    """Rank exchange-market trend candidates without claiming executable arbitrage.

    Prices remain in the feed's original quote currency. Repeated
    unchanged snapshots count as time coverage, but confidence also considers
    how many distinct prices were actually observed.
    """
    if not league.strip():
        raise ValueError("league is required")
    if not 0 <= min_change_pct <= 90:
        raise ValueError("min_change_pct must be between 0 and 90")
    if not 4 <= min_samples <= 100:
        raise ValueError("min_samples must be between 4 and 100")
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200")

    current_time = _as_utc(now or datetime.now(UTC))
    cutoff = current_time - timedelta(hours=max_age_hours)
    grouped: dict[tuple[str, str, str, str], list[MarketObservation]] = defaultdict(list)

    for observation in observations:
        if observation.category not in {MarketCategory.CURRENCY, MarketCategory.EXCHANGE}:
            continue
        if observation.price_kind != PriceKind.LISTING:
            continue
        if observation.league.casefold() != league.casefold():
            continue
        if (
            not math.isfinite(observation.price_amount)
            or observation.price_amount <= 0
            or not observation.price_currency.strip()
        ):
            continue
        observed_at = _as_utc(observation.observed_at)
        if observed_at < cutoff or observed_at > current_time + timedelta(minutes=5):
            continue
        key = (
            observation.item_name.casefold(),
            observation.price_currency.casefold(),
            (observation.exchange_type or observation.category.value).casefold(),
            observation.source.casefold(),
        )
        grouped[key].append(observation)

    signals: list[dict[str, object]] = []
    for history in grouped.values():
        history.sort(key=lambda item: _as_utc(item.observed_at))
        # Keep a rolling seven-day window so old regimes do not dominate.
        latest_at = _as_utc(history[-1].observed_at)
        window_start = latest_at - timedelta(days=7)
        history = [item for item in history if _as_utc(item.observed_at) >= window_start]
        if len(history) < min_samples:
            continue

        latest = history[-1]
        latest_price = float(latest.price_amount)
        prior_prices = [float(item.price_amount) for item in history[:-1]]
        baseline = float(median(prior_prices))
        if baseline <= 0:
            continue
        deviation_pct = (latest_price - baseline) / baseline * 100.0

        momentum_pct: float | None = None
        if len(history) >= 6:
            previous_window = [float(item.price_amount) for item in history[-6:-3]]
            recent_window = [float(item.price_amount) for item in history[-3:]]
            previous_level = float(median(previous_window))
            if previous_level > 0:
                momentum_pct = (
                    (float(median(recent_window)) - previous_level) / previous_level * 100.0
                )

        if deviation_pct <= -min_change_pct:
            signal = (
                "buy_watch"
                if momentum_pct is None or momentum_pct >= -2.0
                else "wait_for_stabilization"
            )
        elif deviation_pct >= min_change_pct:
            signal = "sell_watch" if momentum_pct is None or momentum_pct <= 2.0 else "rally_watch"
        elif momentum_pct is not None and momentum_pct >= min_change_pct:
            signal = "momentum_up"
        elif momentum_pct is not None and momentum_pct <= -min_change_pct:
            signal = "momentum_down"
        else:
            signal = "neutral"

        distinct_prices = len({round(float(item.price_amount), 8) for item in history})
        sample_count = len(history)
        confidence = (
            "high"
            if sample_count >= 12 and distinct_prices >= 4
            else "medium"
            if sample_count >= 7 and distinct_prices >= 3
            else "low"
        )
        age_hours = max(0.0, (current_time - latest_at).total_seconds() / 3600.0)
        signals.append(
            {
                "item_name": latest.item_name,
                "exchange_type": latest.exchange_type or latest.category.value,
                "volume_primary_value": latest.volume_primary_value,
                "max_volume_currency": latest.max_volume_currency,
                "max_volume_rate": latest.max_volume_rate,
                "league": latest.league,
                "price": latest_price,
                "quote_currency": latest.price_currency,
                "historical_median": baseline,
                "deviation_pct": deviation_pct,
                "momentum_pct": momentum_pct,
                "signal": signal,
                "confidence": confidence,
                "sample_count": sample_count,
                "distinct_prices": distinct_prices,
                "source": latest.source,
                "observed_at": latest.observed_at.isoformat(),
                "age_hours": age_hours,
            }
        )

    priority = {
        "buy_watch": 0,
        "sell_watch": 1,
        "wait_for_stabilization": 2,
        "rally_watch": 3,
        "momentum_up": 4,
        "momentum_down": 5,
        "neutral": 6,
    }
    signals.sort(
        key=lambda row: (
            priority[str(row["signal"])],
            -abs(float(row["deviation_pct"])),
            -int(row["sample_count"]),
        )
    )
    return signals[:limit]
