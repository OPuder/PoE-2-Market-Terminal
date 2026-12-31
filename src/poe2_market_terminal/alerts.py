"""Price alert matching rules for fresh, source-attributed observations."""

from __future__ import annotations

from datetime import UTC, datetime

from .market import MarketObservation


def matches_price_alert(alert: dict[str, object], observation: MarketObservation) -> bool:
    """Return whether an observation satisfies an alert's visible matching rules."""
    if observation.price_kind.value not in {"listing", "completed_trade"}:
        return False
    if str(alert.get("league", "")).casefold() != observation.league.casefold():
        return False
    query = str(alert.get("item_query", "")).strip().casefold()
    if not query or query not in observation.item_name.casefold():
        return False
    price_kind = str(alert.get("price_kind", "any"))
    if price_kind != "any" and price_kind != observation.price_kind.value:
        return False
    price = observation.normalized_divine()
    if price is None or price > float(alert["target_divine"]):
        return False
    observed_at = observation.observed_at
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    age_hours = (datetime.now(UTC) - observed_at.astimezone(UTC)).total_seconds() / 3600
    return -0.05 <= age_hours <= int(alert.get("max_age_hours", 24))
