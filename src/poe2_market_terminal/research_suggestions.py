"""Evidence-driven suggestions for Tablet and Waystone research tasks."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from .market import PriceKind
from .mod_valuation import ModComboObservation


def suggest_research_candidates(
    observations: list[ModComboObservation],
    existing_tasks: list[dict[str, Any]],
    *,
    league: str,
    now: datetime | None = None,
    max_age_hours: int = 36,
    min_samples: int = 3,
    limit: int = 50,
) -> list[dict[str, object]]:
    """Suggest exact Tablet/Waystone combinations with an evidence gap.

    Source, price kind and quote currency remain isolated while evaluating evidence.
    Suggestions never claim an item is currently listed or profitable.
    """
    if not 1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between 1 and 720")
    if not 1 <= min_samples <= 100:
        raise ValueError("min_samples must be between 1 and 100")
    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200")

    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=UTC)
    else:
        current_time = current_time.astimezone(UTC)
    cutoff = current_time - timedelta(hours=max_age_hours)
    league_key = league.strip().casefold()

    queued = {
        (
            str(task["item_family"]).casefold(),
            str(task["item_base"]).casefold(),
            int(task["tier"]),
            str(task["league"]).casefold(),
            tuple(sorted(str(mod).casefold() for mod in task["mods"])),
        )
        for task in existing_tasks
    }
    groups: dict[tuple[object, ...], list[ModComboObservation]] = defaultdict(list)
    for observation in observations:
        if observation.item_family.casefold() not in {"tablet", "waystone"}:
            continue
        if observation.tier is None:
            continue
        if observation.league.casefold() != league_key:
            continue
        if observation.price_kind not in {PriceKind.LISTING, PriceKind.COMPLETED_TRADE}:
            continue
        observed_at = observation.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        else:
            observed_at = observed_at.astimezone(UTC)
        if observed_at > current_time + timedelta(minutes=5):
            continue
        identity = (
            observation.item_family.casefold(),
            observation.item_base.casefold(),
            observation.tier or 0,
            observation.league.casefold(),
            observation.source.casefold(),
            observation.price_kind.value,
            observation.price_currency.casefold(),
            tuple(sorted(mod.casefold() for mod in observation.mods)),
        )
        groups[identity].append(observation)

    candidates: dict[tuple[object, ...], dict[str, object]] = {}
    for identity, records in groups.items():
        family, base, tier, league_id, _source, price_kind, _currency, mods_key = identity
        queue_key = (family, base, tier, league_id, mods_key)
        if queue_key in queued:
            continue
        latest = max(records, key=lambda row: row.observed_at)
        latest_at = latest.observed_at
        if latest_at.tzinfo is None:
            latest_at = latest_at.replace(tzinfo=UTC)
        else:
            latest_at = latest_at.astimezone(UTC)
        age_hours = max(0.0, (current_time - latest_at).total_seconds() / 3600)
        priced_count = sum(row.normalized_divine() is not None for row in records)
        if latest_at < cutoff:
            reason = "stale_market_data"
            priority = 90
            explanation = f"Latest comparable {price_kind} evidence is {age_hours:.1f} hours old."
        elif priced_count == 0:
            reason = "unpriced_market_data"
            priority = 85
            explanation = (
                "No observation in this source/price-basis group has a trusted Divine value."
            )
        elif len(records) < min_samples:
            reason = "low_sample_count"
            priority = 70
            explanation = (
                f"Only {len(records)} comparable observations; {min_samples} are required."
            )
        else:
            continue

        candidate = {
            "item_family": latest.item_family,
            "item_base": latest.item_base,
            "tier": int(tier),
            "mods": sorted(latest.mods, key=str.casefold),
            "league": latest.league,
            "priority": priority,
            "reason": reason,
            "notes": explanation,
            "sample_count": len(records),
            "priced_sample_count": priced_count,
            "latest_source": latest.source,
            "price_kind": price_kind,
            "latest_observed_at": latest_at.isoformat(),
            "age_hours": round(age_hours, 2),
        }
        previous = candidates.get(queue_key)
        if previous is None or (
            priority,
            age_hours,
            -len(records),
        ) > (
            int(previous["priority"]),
            float(previous["age_hours"]),
            -int(previous["sample_count"]),
        ):
            candidates[queue_key] = candidate

    return sorted(
        candidates.values(),
        key=lambda row: (
            -int(row["priority"]),
            -float(row["age_hours"]),
            str(row["item_base"]).casefold(),
            int(row["tier"]),
        ),
    )[:limit]
