"""Market-wide regime summary from stored, comparable listing snapshots."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from .market import MarketObservation, PriceKind


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def summarize_market_regime(
    observations: list[MarketObservation],
    *,
    league: str,
    max_age_hours: int = 36,
    min_samples: int = 4,
    now: datetime | None = None,
) -> dict[str, object]:
    """Summarize breadth and dispersion without mixing unlike quote series."""
    if not league.strip():
        raise ValueError("league is required")
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 4 <= min_samples <= 100:
        raise ValueError("min_samples must be between 4 and 100")

    current = _utc(now or datetime.now(UTC))
    cutoff = current - timedelta(hours=max_age_hours)
    grouped: dict[tuple[str, str, str, str], list[MarketObservation]] = defaultdict(list)
    for item in observations:
        if item.price_kind != PriceKind.LISTING or item.league.casefold() != league.casefold():
            continue
        if item.price_amount <= 0 or not item.price_currency.strip():
            continue
        observed = _utc(item.observed_at)
        if observed < cutoff or observed > current + timedelta(minutes=5):
            continue
        key = (
            item.category.value,
            item.item_name.casefold(),
            item.price_currency.casefold(),
            item.source.casefold(),
        )
        grouped[key].append(item)

    assets: list[dict[str, object]] = []
    for history in grouped.values():
        history.sort(key=lambda item: _utc(item.observed_at))
        if len(history) < min_samples:
            continue
        latest = history[-1]
        baseline = float(median([float(item.price_amount) for item in history[:-1]]))
        if baseline <= 0:
            continue
        deviation = (float(latest.price_amount) - baseline) / baseline * 100
        prior = [float(item.price_amount) for item in history[:-1]]
        prior_median = float(median(prior))
        volatility = (
            float(median([abs(value - prior_median) for value in prior])) / prior_median * 100
            if prior_median > 0 else None
        )
        age = max(0.0, (current - _utc(latest.observed_at)).total_seconds() / 3600)
        direction = "up" if deviation >= 3 else "down" if deviation <= -3 else "flat"
        assets.append(
            {
                "item_name": latest.item_name,
                "category": latest.category.value,
                "source": latest.source,
                "quote_currency": latest.price_currency,
                "latest_price": float(latest.price_amount),
                "baseline_price": baseline,
                "change_pct": deviation,
                "volatility_pct": volatility,
                "sample_count": len(history),
                "age_hours": age,
                "observed_at": latest.observed_at.isoformat(),
                "direction": direction,
            }
        )

    categories: dict[str, list[dict[str, object]]] = defaultdict(list)
    for asset in assets:
        categories[str(asset["category"])].append(asset)

    category_rows = []
    for category, rows in sorted(categories.items()):
        total = len(rows)
        up = sum(row["direction"] == "up" for row in rows)
        down = sum(row["direction"] == "down" for row in rows)
        flat = total - up - down
        changes = [float(row["change_pct"]) for row in rows]
        vols = [float(row["volatility_pct"]) for row in rows if row["volatility_pct"] is not None]
        ages = [float(row["age_hours"]) for row in rows]
        breadth = (up - down) / total * 100 if total else 0.0
        category_rows.append(
            {
                "category": category,
                "tracked_assets": total,
                "up": up,
                "down": down,
                "flat": flat,
                "breadth_pct": breadth,
                "median_change_pct": float(median(changes)),
                "median_volatility_pct": float(median(vols)) if vols else None,
                "max_age_hours": max(ages),
                "status": (
                    "uptrend"
                    if breadth >= 20
                    else "downtrend"
                    if breadth <= -20
                    else "mixed"
                ),
            }
        )

    total_assets = len(assets)
    up = sum(row["direction"] == "up" for row in assets)
    down = sum(row["direction"] == "down" for row in assets)
    flat = total_assets - up - down
    breadth = (up - down) / total_assets * 100 if total_assets else None
    status = (
        "insufficient"
        if total_assets == 0
        else "broad_uptrend"
        if breadth is not None and breadth >= 20
        else "broad_downtrend"
        if breadth is not None and breadth <= -20
        else "mixed"
    )
    return {
        "league": league,
        "status": status,
        "tracked_assets": total_assets,
        "up": up,
        "down": down,
        "flat": flat,
        "breadth_pct": breadth,
        "categories": category_rows,
        "assets": sorted(assets, key=lambda row: abs(float(row["change_pct"])), reverse=True)[:30],
        "minimum_samples": min_samples,
        "max_age_hours": max_age_hours,
        "method": "Each asset is compared only with its own prior median, keeping category, source, league and quote currency separate.",
        "limitations": [
            "This is breadth across tracked listing snapshots, not the entire PoE 2 economy.",
            "Listing movement is not completed-trade demand or executable liquidity.",
            "A market regime is descriptive context, not a buy/sell instruction or profit forecast.",
        ],
    }
