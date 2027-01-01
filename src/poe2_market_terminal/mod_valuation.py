"""Mod-combination observations and Path of Exile 2 stash regex generation."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import UTC, datetime
from statistics import median

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .market import PriceKind


class ModComboObservation(BaseModel):
    """Observed market value for an item base with a complete set of explicit mods."""

    model_config = ConfigDict(frozen=True)

    source: str = Field(min_length=1, max_length=120)
    league: str = Field(min_length=1, max_length=120)
    item_base: str = Field(min_length=1, max_length=160)
    item_name: str | None = Field(default=None, max_length=200)
    item_family: str = Field(default="equipment", min_length=1, max_length=40)
    tier: int | None = Field(default=None, ge=1, le=20)
    mods: list[str] = Field(default_factory=list, max_length=12)
    price_amount: float = Field(gt=0)
    price_currency: str = Field(min_length=1, max_length=40)
    divine_value: float | None = Field(default=None, gt=0)
    price_kind: PriceKind = PriceKind.LISTING
    observed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("mods")
    @classmethod
    def clean_mods(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len({value.casefold() for value in cleaned}):
            raise ValueError("Duplicate modifiers are not allowed.")
        return cleaned

    def normalized_divine(self) -> float | None:
        if self.price_currency.casefold() in {"divine", "divine orb", "div"}:
            return self.price_amount
        return self.divine_value


class RegexRequest(BaseModel):
    item_base: str | None = Field(default=None, max_length=160)
    mods: list[str] = Field(min_length=1, max_length=12)
    max_length: int = Field(default=250, ge=1, le=250)


def build_stash_regex(request: RegexRequest) -> dict[str, object]:
    """Build PoE2's quoted AND-groups for the in-game stash/vendor search box."""
    terms = [term.strip() for term in [request.item_base or "", *request.mods] if term.strip()]
    if not terms:
        raise ValueError("Enter an item base or at least one modifier.")

    escaped_terms = [re.escape(term).replace(r"\ ", " ").replace('"', r'\\"') for term in terms]
    pattern = " ".join(f'"{term}"' for term in escaped_terms)
    length = len(pattern)
    return {
        "pattern": pattern,
        "length": length,
        "max_length": request.max_length,
        "fits": length <= request.max_length,
        "terms": terms,
        "match_logic": "Every quoted group must match (AND).",
    }


def summarize_mod_observations(
    observations: list[ModComboObservation],
) -> list[dict[str, object]]:
    """Summarize exact base + mod combinations; never infer a price for an unseen combo."""
    groups: dict[
        tuple[str, str, str, str, str, str, int | None, tuple[str, ...]], list[ModComboObservation]
    ] = defaultdict(list)
    for observation in observations:
        key = (
            observation.item_base.casefold(),
            observation.league.casefold(),
            observation.source.casefold(),
            observation.price_kind.value,
            observation.price_currency.casefold(),
            observation.item_family.casefold(),
            observation.tier,
            tuple(sorted(mod.casefold() for mod in observation.mods)),
        )
        groups[key].append(observation)

    summaries: list[dict[str, object]] = []
    base_medians: dict[tuple[str, str, str, str, str, str, int | None], float] = {}
    for (
        base_key,
        league_key,
        source_key,
        price_kind,
        currency_key,
        family_key,
        tier,
        mods_key,
    ), records in groups.items():
        values = [value for record in records if (value := record.normalized_divine()) is not None]
        if not mods_key and values:
            base_medians[
                (base_key, league_key, source_key, price_kind, currency_key, family_key, tier)
            ] = (
                median(values)
            )

    for (
        base_key,
        league_key,
        source_key,
        price_kind,
        currency_key,
        family_key,
        tier,
        _,
    ), records in groups.items():
        latest = max(records, key=lambda record: record.observed_at)
        values = [value for record in records if (value := record.normalized_divine()) is not None]
        native_values = [record.price_amount for record in records]
        mods = sorted(latest.mods, key=str.casefold)
        baseline = (
            base_medians.get(
                (base_key, league_key, source_key, price_kind, currency_key, family_key, tier)
            )
            if mods
            else None
        )
        median_value = median(values) if values else None
        summaries.append(
            {
                "item_base": latest.item_base,
                "item_name": latest.item_name,
                "league": latest.league,
                "mods": mods,
                "sample_count": len(records),
                "priced_sample_count": len(values),
                "price_currency": latest.price_currency,
                "min_price": min(native_values),
                "median_price": median(native_values),
                "max_price": max(native_values),
                "min_divine": min(values) if values else None,
                "median_divine": median_value,
                "max_divine": max(values) if values else None,
                "premium_vs_base_divine": (
                    round(median_value - baseline, 3)
                    if median_value is not None and baseline is not None
                    else None
                ),
                "price_kind": price_kind,
                "item_family": latest.item_family,
                "tier": latest.tier,
                "latest_source": latest.source,
                "latest_observed_at": latest.observed_at.isoformat(),
            }
        )

    return sorted(
        summaries,
        key=lambda item: (
            item["premium_vs_base_divine"] is None,
            -(item["premium_vs_base_divine"] or 0),
            item["median_divine"] is None,
            -(item["median_divine"] or 0),
            str(item["item_base"]).casefold(),
        ),
    )
