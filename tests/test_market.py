from datetime import datetime, timezone

from poe2_market_terminal.market import (
    MarketCategory,
    MarketObservation,
    PriceKind,
)


def test_divine_price_normalizes_without_exchange_rate():
    observation = MarketObservation(
        source="test",
        league="Standard",
        item_name="Divine Orb",
        category=MarketCategory.CURRENCY,
        price_amount=2.5,
        price_currency="Divine",
        price_kind=PriceKind.LISTING,
    )
    assert observation.normalized_divine() == 2.5


def test_non_divine_price_requires_conversion():
    observation = MarketObservation(
        source="test",
        league="Standard",
        item_name="Exalted Orb",
        category=MarketCategory.CURRENCY,
        price_amount=10,
        price_currency="Exalted",
    )
    assert observation.normalized_divine() is None
    assert observation.normalized_divine(0.02) == 0.2


def test_observation_keeps_listing_and_timestamp():
    timestamp = datetime(2026, 12, 31, tzinfo=timezone.utc)
    observation = MarketObservation(
        source="test",
        league="Standard",
        item_name="Example Unique",
        category=MarketCategory.UNIQUE,
        price_amount=1,
        price_currency="Divine",
        price_kind=PriceKind.LISTING,
        observed_at=timestamp,
    )
    assert observation.price_kind is PriceKind.LISTING
    assert observation.observed_at == timestamp
