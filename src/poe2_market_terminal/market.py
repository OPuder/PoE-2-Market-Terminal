"""Market observation types; asking prices are not treated as completed sales."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class MarketCategory(StrEnum):
    CURRENCY = "currency"
    EXCHANGE = "exchange"
    UNIQUE = "unique"
    RARE = "rare"
    CRAFTING = "crafting"
    OTHER = "other"
    TABLET = "tablet"
    WAYSTONE = "waystone"


class PriceKind(StrEnum):
    LISTING = "listing"
    COMPLETED_TRADE = "completed_trade"
    ESTIMATE = "estimate"


class MarketObservation(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: str = Field(min_length=1)
    source_id: str | None = None
    league: str = Field(min_length=1)
    item_name: str = Field(min_length=1)
    category: MarketCategory = MarketCategory.OTHER
    price_amount: float = Field(gt=0)
    price_currency: str = Field(min_length=1)
    divine_value: float | None = Field(default=None, gt=0)
    exchange_type: str | None = None
    volume_primary_value: float | None = Field(default=None, ge=0)
    max_volume_currency: str | None = None
    max_volume_rate: float | None = Field(default=None, gt=0)
    sparkline: object | None = None
    item_base: str | None = None
    item_family: str | None = None
    tier: int | None = Field(default=None, ge=1, le=20)
    mods: list[str] = Field(default_factory=list, max_length=12)
    price_kind: PriceKind = PriceKind.LISTING
    observed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def normalized_divine(self, divine_rate: float | None = None) -> float | None:
        """Return a Divine-denominated value when a conversion is known."""
        if self.price_currency.lower() in {"divine", "divine orb"}:
            return self.price_amount
        if self.divine_value is not None:
            return self.divine_value
        return divine_rate * self.price_amount if divine_rate is not None else None
