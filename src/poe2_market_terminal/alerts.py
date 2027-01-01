"""Price alert matching rules for fresh, source-attributed observations."""

from __future__ import annotations

from datetime import UTC, datetime

from .market import MarketObservation


def matches_watch_target(alert: dict[str, object], observation: MarketObservation) -> bool:
    """Match item identity and market scope without applying the alert price threshold."""
    if observation.price_kind.value not in {"listing", "completed_trade"}:
        return False
    if (
        str(alert.get("watch_type", "item")) == "currency"
        and observation.category.value != "currency"
    ):
        return False
    if (
        str(alert.get("watch_type", "item")) == "item"
        and observation.category.value == "currency"
    ):
        return False
    if str(alert.get("league", "")).casefold() != observation.league.casefold():
        return False
    query = str(alert.get("item_query", "")).strip().casefold()
    if not query or query not in observation.item_name.casefold():
        return False
    price_kind = str(alert.get("price_kind", "any"))
    if price_kind != "any" and price_kind != observation.price_kind.value:
        return False
    item_base = str(alert.get("item_base", "")).strip().casefold()
    if item_base and item_base != str(observation.item_base or "").casefold():
        return False
    item_family = str(alert.get("item_family", "")).strip().casefold()
    if item_family and item_family != str(observation.item_family or "").casefold():
        return False
    if alert.get("tier") is not None and alert.get("tier") != observation.tier:
        return False
    required_mods = {
        str(mod).strip().casefold() for mod in alert.get("mods", []) if str(mod).strip()
    }
    observed_mods = {str(mod).strip().casefold() for mod in observation.mods}
    if required_mods:
        if str(alert.get("mods_match", "contains")) == "exact":
            if required_mods != observed_mods:
                return False
        elif not required_mods.issubset(observed_mods):
            return False
    return True


def matches_price_alert(alert: dict[str, object], observation: MarketObservation) -> bool:
    """Return whether an observation satisfies an alert's visible matching rules."""
    if not matches_watch_target(alert, observation):
        return False
    price = observation.normalized_divine()
    if price is None or price > float(alert["target_divine"]):
        return False
    observed_at = observation.observed_at
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    age_hours = (datetime.now(UTC) - observed_at.astimezone(UTC)).total_seconds() / 3600
    return -0.05 <= age_hours <= int(alert.get("max_age_hours", 24))
