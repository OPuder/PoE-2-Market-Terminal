"""Ingame-style item price-check preparation and listing validation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from statistics import median
from urllib.parse import quote

from pydantic import BaseModel, Field

from .item_import import ItemTextRequest, parse_item_text
from .market import MarketCategory, MarketObservation, PriceKind


class PriceCheckRequest(ItemTextRequest):
    league: str = Field(default="poe2", min_length=1, max_length=100)


class PriceListingRequest(BaseModel):
    item_name: str = Field(min_length=1, max_length=200)
    item_base: str = Field(min_length=1, max_length=200)
    league: str = Field(min_length=1, max_length=100)
    price_amount: float = Field(gt=0, le=1_000_000_000)
    price_currency: str = Field(min_length=1, max_length=40)
    source_id: str | None = Field(default=None, max_length=200)
    mods: list[str] = Field(default_factory=list, max_length=12)
    item_family: str | None = Field(default=None, pattern="^(equipment|tablet|waystone)$")
    tier: int | None = Field(default=None, ge=1, le=20)


def prepare_price_check(request: PriceCheckRequest) -> dict[str, object]:
    """Parse copied item text and prepare the official PoE 2 trade search page."""
    parsed = parse_item_text(ItemTextRequest(item_text=request.item_text))
    trade_url = f"https://www.pathofexile.com/trade2/search/{quote(request.league, safe='')}"
    return {
        **parsed,
        "league": request.league,
        "trade_url": trade_url,
        "workflow": "Open the trade page, review matching listings, then record a visible asking price.",
        "price_kind": "listing",
        "automatic_trade_execution": False,
    }


def listing_observation(request: PriceListingRequest) -> MarketObservation:
    """Create a timestamped listing observation from a user-verified trade result."""
    lowered = request.item_name.casefold()
    base = request.item_base.casefold()
    family = request.item_family or (
        "waystone" if "waystone" in base else "tablet" if "tablet" in base else "equipment"
    )
    category = (
        MarketCategory.WAYSTONE
        if family == "waystone"
        else MarketCategory.TABLET
        if family == "tablet"
        else MarketCategory.UNIQUE
        if request.item_base.casefold() in lowered
        else MarketCategory.RARE
    )
    return MarketObservation(
        source="Exiled-style ingame price check (user verified)",
        source_id=request.source_id,
        league=request.league,
        item_name=request.item_name.strip(),
        category=category,
        price_amount=request.price_amount,
        price_currency=request.price_currency.strip(),
        item_base=request.item_base.strip(),
        item_family=family,
        tier=request.tier,
        mods=[mod.strip() for mod in request.mods if mod.strip()],
        price_kind=PriceKind.LISTING,
    )


class PriceSniperRequest(PriceListingRequest):
    """User-reviewed asking price to compare with exact local market history."""


class CandidateReviewRequest(PriceSniperRequest):
    """One review request spanning market evidence, mod valuation and profit scenario."""

    sale_price: float | None = Field(default=None, gt=0, le=1_000_000_000)
    sale_currency: str = Field(default="divine", pattern="^(divine|exalted|chaos)$")
    sale_price_basis: str = Field(
        default="completed_trade", pattern="^(listing|completed_trade|manual_estimate)$"
    )
    additional_cost_divine: float = Field(default=0, ge=0, le=1_000_000_000)
    fee_pct: float | None = Field(default=None, ge=0, le=100)
    fixed_fee_sale_currency: float | None = Field(default=None, ge=0, le=1_000_000_000)




def review_candidate(
    request: CandidateReviewRequest,
    market_observations: list[MarketObservation],
    mod_observations: list[object],
    rates: dict[str, float],
    *,
    max_age_hours: float = 36,
) -> dict[str, object]:
    """Combine the Sniper, exact Mod Intelligence evidence and an optional fee-aware scenario."""
    from .mod_valuation import summarize_mod_observations
    from .profit_calculator import ProfitCalculationRequest, calculate_profit

    if max_age_hours <= 0:
        raise ValueError("max_age_hours must be greater than zero")

    sniper_request = PriceSniperRequest(
        **request.model_dump(include=set(PriceSniperRequest.model_fields))
    )
    sniper = evaluate_listing(sniper_request, market_observations)
    candidate = listing_observation(sniper_request)
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=max_age_hours)
    wanted_mods = tuple(sorted(mod.strip().casefold() for mod in candidate.mods))
    exact_mods = []
    for observation in mod_observations:
        kind = observation.price_kind.value
        if kind not in {"listing", "completed_trade"}:
            continue
        observed_at = observation.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        observed_at = observed_at.astimezone(UTC)
        if not cutoff <= observed_at <= now + timedelta(minutes=5):
            continue
        if observation.league.casefold() != candidate.league.casefold():
            continue
        if observation.item_base.strip().casefold() != candidate.item_base.casefold():
            continue
        if observation.item_family.casefold() != (candidate.item_family or "equipment").casefold():
            continue
        if observation.tier != candidate.tier:
            continue
        observed_mods = tuple(sorted(mod.strip().casefold() for mod in observation.mods))
        if observed_mods != wanted_mods:
            continue
        exact_mods.append(observation)

    valuations = summarize_mod_observations(exact_mods)
    mod_intelligence: dict[str, object] = {
        "matches": valuations,
        "sample_count": sum(int(row["sample_count"]) for row in valuations),
        "max_age_hours": max_age_hours,
        "matching_policy": (
            "Exact league, item base, family, tier and complete modifier set; "
            "fresh listing and completed-trade observations only. Estimates excluded."
        ),
        "message": (
            "Exact fresh Mod Intelligence observations found."
            if valuations
            else "No fresh exact-match Mod Intelligence observations. No mod premium is inferred."
        ),
    }

    if request.sale_price is None:
        profit_scenario: dict[str, object] = {
            "status": "not_requested",
            "message": "Enter an expected sale price to calculate a gross/net scenario.",
        }
    else:
        buy_currency = _currency_key(candidate.price_currency)
        if buy_currency not in {"divine", "exalted", "chaos"}:
            profit_scenario = {
                "status": "unsupported_buy_currency",
                "message": "Profit calculation supports Divine, Exalted and Chaos buy prices only.",
            }
        else:
            profit_request = ProfitCalculationRequest(
                buy_price=candidate.price_amount,
                buy_currency=buy_currency,
                sale_price=request.sale_price,
                sale_currency=request.sale_currency,
                quantity=1,
                additional_cost_divine=request.additional_cost_divine,
                fee_pct=request.fee_pct,
                fixed_fee_sale_currency=request.fixed_fee_sale_currency,
                sale_price_basis=request.sale_price_basis,
            )
            profit_scenario = calculate_profit(profit_request, rates)

    return {
        "candidate": sniper["candidate"],
        "sniper": sniper,
        "mod_intelligence": mod_intelligence,
        "profit_scenario": profit_scenario,
        "automatic_trading": False,
        "review_policy": (
            "The Sniper verdict is based on asking listings; Mod Intelligence keeps listing "
            "and completed-trade values separate; profit is a user-entered scenario. "
            "No sale probability, liquidity or guaranteed profit is inferred."
        ),
    }


def _currency_key(value: str) -> str:
    normalized = value.strip().casefold()
    for suffix in (" orb", " orbs"):
        if normalized.endswith(suffix):
            return normalized[: -len(suffix)]
    return normalized


def evaluate_listing(
    request: PriceSniperRequest,
    observations: list[MarketObservation],
    *,
    min_samples: int = 3,
    max_age_hours: float = 36,
) -> dict[str, object]:
    """Compare a candidate with fresh exact matches; keep price kinds separate."""
    if not 2 <= min_samples <= 100:
        raise ValueError("min_samples must be between 2 and 100")
    if max_age_hours <= 0:
        raise ValueError("max_age_hours must be greater than zero")

    candidate = listing_observation(request)
    currency = _currency_key(candidate.price_currency)
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=max_age_hours)
    grouped: dict[str, list[tuple[MarketObservation, float]]] = {
        "listing": [],
        "completed_trade": [],
    }

    for observation in observations:
        kind = observation.price_kind.value
        if kind not in grouped:
            continue
        observed_at = observation.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        observed_at = observed_at.astimezone(UTC)
        if not cutoff <= observed_at <= now + timedelta(minutes=5):
            continue
        if observation.league.casefold() != candidate.league.casefold():
            continue
        if (observation.item_base or "").strip().casefold() != candidate.item_base.casefold():
            continue
        if (observation.item_family or "equipment").casefold() != (
            candidate.item_family or "equipment"
        ).casefold():
            continue
        if observation.tier != candidate.tier:
            continue
        observed_mods = tuple(sorted(mod.strip().casefold() for mod in observation.mods))
        candidate_mods = tuple(sorted(mod.strip().casefold() for mod in candidate.mods))
        if observed_mods != candidate_mods:
            continue
        if _currency_key(observation.price_currency) != currency:
            continue
        if observation.price_amount <= 0:
            continue
        grouped[kind].append((observation, observation.price_amount))

    summaries: dict[str, dict[str, object] | None] = {}
    deviations: dict[str, float | None] = {}
    for kind, entries in grouped.items():
        values = [value for _, value in entries]
        if not values:
            summaries[kind] = None
            deviations[kind] = None
            continue
        baseline = float(median(values))
        timestamps = [
            item.observed_at.replace(tzinfo=UTC)
            if item.observed_at.tzinfo is None
            else item.observed_at.astimezone(UTC)
            for item, _ in entries
        ]
        summaries[kind] = {
            "sample_count": len(values),
            "median": round(baseline, 6),
            "minimum": round(min(values), 6),
            "maximum": round(max(values), 6),
            "freshest_at": max(timestamps).isoformat(),
            "oldest_sample_age_hours": round(
                max(0.0, (now - min(timestamps)).total_seconds() / 3600), 2
            ),
            "sufficient_history": len(values) >= min_samples,
        }
        deviations[kind] = round((candidate.price_amount - baseline) / baseline * 100, 2)

    listing = summaries["listing"]
    completed = summaries["completed_trade"]
    listing_deviation = deviations["listing"]
    completed_deviation = deviations["completed_trade"]
    if listing is None or int(listing["sample_count"]) < min_samples:
        verdict = "insufficient_history"
        explanation = (
            f"Need at least {min_samples} fresh exact-match asking listings in the same currency."
        )
    elif listing_deviation is not None and listing_deviation <= -15:
        verdict = "potentially_underpriced"
        explanation = (
            "The entered ask is at least 15% below the comparable asking-listing median. "
            "This is a research lead, not proof of liquidity or profit."
        )
    else:
        verdict = "watch"
        explanation = (
            "The entered ask is not at least 15% below the comparable asking-listing median."
        )

    if completed is None or int(completed["sample_count"]) < min_samples:
        trade_context = (
            "No sufficient completed-trade history; only asking listings can be compared."
        )
    elif completed_deviation is not None and completed_deviation <= 0:
        trade_context = "The candidate is at or below the completed-trade median."
    else:
        trade_context = "The candidate is above the completed-trade median."

    return {
        "verdict": verdict,
        "explanation": explanation,
        "trade_context": trade_context,
        "candidate": {
            "item_name": candidate.item_name,
            "item_base": candidate.item_base,
            "league": candidate.league,
            "item_family": candidate.item_family,
            "tier": candidate.tier,
            "mods": candidate.mods,
            "price": candidate.price_amount,
            "currency": candidate.price_currency,
            "price_kind": "listing",
        },
        "comparisons": summaries,
        "deviation_pct": deviations,
        "minimum_samples": min_samples,
        "max_age_hours": max_age_hours,
        "matching_policy": (
            "Exact league, item base, family, tier, modifiers and quote currency; "
            "fresh observations only; listing and completed-trade histories are separate."
        ),
        "automatic_trade_execution": False,
    }
