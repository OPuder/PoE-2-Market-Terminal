"""Indicative currency cross-rates from comparable market snapshots."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import combinations

from .market import MarketCategory, MarketObservation, PriceKind


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def build_exchange_matrix(
    observations: list[MarketObservation],
    *,
    league: str,
    max_age_hours: int = 36,
    now: datetime | None = None,
    limit: int = 250,
) -> dict[str, object]:
    """Build pairwise indicative rates from quotes sharing source and quote currency.

    If one unit of A is quoted at 0.18 Divine and one unit of B at 0.01
    Divine, the indicative cross-rate is 18 B per A. This is a relative
    valuation from one-sided aggregate listing snapshots, not a fillable
    exchange offer or guaranteed arbitrage.
    """
    if not league.strip():
        raise ValueError("league is required")
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")

    current_time = _utc(now or datetime.now(UTC))
    cutoff = current_time - timedelta(hours=max_age_hours)
    groups: dict[tuple[str, str, str], dict[str, list[MarketObservation]]] = defaultdict(
        lambda: defaultdict(list)
    )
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
        observed_at = _utc(observation.observed_at)
        if observed_at < cutoff or observed_at > current_time + timedelta(minutes=5):
            continue
        key = (
            observation.source.casefold(),
            observation.price_currency.casefold(),
            observation.league.casefold(),
        )
        item_key = (
            observation.item_name.casefold()
            + "::"
            + (observation.exchange_type or observation.category.value).casefold()
        )
        groups[key][item_key].append(observation)

    pairs: list[dict[str, object]] = []
    for (source_key, _quote_key, _), histories in groups.items():
        latest_by_name: dict[str, MarketObservation] = {}
        sample_counts: dict[str, int] = {}
        for name, history in histories.items():
            history.sort(key=lambda item: _utc(item.observed_at))
            latest_by_name[name] = history[-1]
            sample_counts[name] = len(history)

        names = sorted(latest_by_name)
        if latest_by_name:
            reference_currency = next(iter(latest_by_name.values())).price_currency
            reference_key = reference_currency.casefold()
            for asset_key in names:
                asset = latest_by_name[asset_key]
                if asset.item_name.casefold() == reference_key:
                    continue
                asset_at = _utc(asset.observed_at)
                asset_age = max(0.0, (current_time - asset_at).total_seconds() / 3600.0)
                asset_samples = sample_counts[asset_key]
                asset_confidence = (
                    "high"
                    if asset_samples >= 12 and asset_age <= 3
                    else "medium"
                    if asset_samples >= 5 and asset_age <= 12
                    else "low"
                )
                asset_value = float(asset.price_amount)
                pairs.extend(
                    [
                        {
                            "from_currency": asset.item_name,
                            "to_currency": reference_currency,
                            "from_exchange_type": asset.exchange_type or asset.category.value,
                            "to_exchange_type": "reference",
                            "from_volume_primary_value": asset.volume_primary_value,
                            "to_volume_primary_value": None,
                            "from_max_volume_currency": asset.max_volume_currency,
                            "to_max_volume_currency": None,
                            "rate": asset_value,
                            "rate_label": (
                                f"{asset_value:.6g} {reference_currency} per 1 {asset.item_name}"
                            ),
                            "quote_currency": reference_currency,
                            "from_quote_value": asset_value,
                            "to_quote_value": 1.0,
                            "source": asset.source,
                            "league": asset.league,
                            "price_kind": PriceKind.LISTING.value,
                            "sample_count": asset_samples,
                            "confidence": asset_confidence,
                            "observed_at": asset.observed_at.isoformat(),
                            "age_hours": asset_age,
                            "route": f"Primary reference: {reference_currency}",
                            "executable": False,
                        },
                        {
                            "from_currency": reference_currency,
                            "to_currency": asset.item_name,
                            "from_exchange_type": "reference",
                            "to_exchange_type": asset.exchange_type or asset.category.value,
                            "from_volume_primary_value": None,
                            "to_volume_primary_value": asset.volume_primary_value,
                            "from_max_volume_currency": None,
                            "to_max_volume_currency": asset.max_volume_currency,
                            "rate": 1.0 / asset_value,
                            "rate_label": (
                                f"{1.0 / asset_value:.6g} {asset.item_name} "
                                f"per 1 {reference_currency}"
                            ),
                            "quote_currency": reference_currency,
                            "from_quote_value": 1.0,
                            "to_quote_value": asset_value,
                            "source": asset.source,
                            "league": asset.league,
                            "price_kind": PriceKind.LISTING.value,
                            "sample_count": asset_samples,
                            "confidence": asset_confidence,
                            "observed_at": asset.observed_at.isoformat(),
                            "age_hours": asset_age,
                            "route": f"Primary reference: {reference_currency}",
                            "executable": False,
                        },
                    ]
                )
        for left_name, right_name in combinations(names, 2):
            left = latest_by_name[left_name]
            right = latest_by_name[right_name]
            if left.price_currency.casefold() != right.price_currency.casefold():
                continue
            left_value = float(left.price_amount)
            right_value = float(right.price_amount)
            if left_value <= 0 or right_value <= 0:
                continue
            rate = left_value / right_value
            if rate <= 0:
                continue
            observed_at = min(_utc(left.observed_at), _utc(right.observed_at))
            samples = min(sample_counts[left_name], sample_counts[right_name])
            age_hours = max(0.0, (current_time - observed_at).total_seconds() / 3600.0)
            confidence = (
                "high"
                if samples >= 12 and age_hours <= 3
                else "medium"
                if samples >= 5 and age_hours <= 12
                else "low"
            )
            pairs.append(
                {
                    "from_currency": left.item_name,
                    "to_currency": right.item_name,
                    "from_exchange_type": left.exchange_type or left.category.value,
                    "to_exchange_type": right.exchange_type or right.category.value,
                    "from_volume_primary_value": left.volume_primary_value,
                    "to_volume_primary_value": right.volume_primary_value,
                    "from_max_volume_currency": left.max_volume_currency,
                    "to_max_volume_currency": right.max_volume_currency,
                    "rate": rate,
                    "rate_label": f"{rate:.6g} {right.item_name} per 1 {left.item_name}",
                    "quote_currency": left.price_currency,
                    "from_quote_value": left_value,
                    "to_quote_value": right_value,
                    "source": left.source if left.source == right.source else source_key,
                    "league": left.league,
                    "price_kind": PriceKind.LISTING.value,
                    "sample_count": samples,
                    "confidence": confidence,
                    "observed_at": observed_at.isoformat(),
                    "age_hours": age_hours,
                    "route": f"Shared quote: {left.price_currency}",
                    "executable": False,
                }
            )
            pairs.append(
                {
                    "from_currency": right.item_name,
                    "to_currency": left.item_name,
                    "from_exchange_type": right.exchange_type or right.category.value,
                    "to_exchange_type": left.exchange_type or left.category.value,
                    "from_volume_primary_value": right.volume_primary_value,
                    "to_volume_primary_value": left.volume_primary_value,
                    "from_max_volume_currency": right.max_volume_currency,
                    "to_max_volume_currency": left.max_volume_currency,
                    "rate": 1.0 / rate,
                    "rate_label": f"{1.0 / rate:.6g} {left.item_name} per 1 {right.item_name}",
                    "quote_currency": right.price_currency,
                    "from_quote_value": right_value,
                    "to_quote_value": left_value,
                    "source": right.source,
                    "league": right.league,
                    "price_kind": PriceKind.LISTING.value,
                    "sample_count": samples,
                    "confidence": confidence,
                    "observed_at": observed_at.isoformat(),
                    "age_hours": age_hours,
                    "route": f"Shared quote: {right.price_currency}",
                    "executable": False,
                }
            )

    def volume_score(row: dict[str, object]) -> float:
        values = [
            float(value)
            for value in (
                row.get("from_volume_primary_value"),
                row.get("to_volume_primary_value"),
            )
            if value is not None
        ]
        return min(values) if values else -1.0

    pairs.sort(
        key=lambda row: (
            -volume_score(row),
            str(row["from_currency"]).casefold(),
            str(row["to_currency"]).casefold(),
        )
    )
    pairs = pairs[:limit]
    currencies = sorted(
        {str(pair[field]) for pair in pairs for field in ("from_currency", "to_currency")},
        key=str.casefold,
    )
    return {
        "league": league,
        "currencies": currencies,
        "pairs": pairs,
        "pair_count": len(pairs),
        "quote_basis": "Only quotes with the same source, league and quote currency are compared.",
        "limitations": [
            "Rates are derived from aggregate listing snapshots, not executable bid/ask offers.",
            "No fees, spreads, trade limits, stock depth or guaranteed fills are included.",
            "The rate is an indicative cross-rate: units of the target currency per one source currency.",
            "Different quote sources or quote currencies are never mixed.",
        ],
    }
