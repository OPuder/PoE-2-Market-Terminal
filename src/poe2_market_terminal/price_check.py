"""Ingame-style item price-check preparation and listing validation."""

from __future__ import annotations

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
