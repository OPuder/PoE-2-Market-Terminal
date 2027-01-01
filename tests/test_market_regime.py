from datetime import UTC, datetime, timedelta

import pytest

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.market_regime import summarize_market_regime


def observation(
    name,
    price,
    hour,
    *,
    category=MarketCategory.CURRENCY,
    currency="Chaos",
    source="feed",
    league="Standard",
    kind=PriceKind.LISTING,
):
    return MarketObservation(
        source=source,
        league=league,
        item_name=name,
        category=category,
        price_amount=price,
        price_currency=currency,
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=8 - hour),
    )


def test_regime_detects_broad_uptrend_and_category_breadth():
    rows = []
    for name in ("A", "B", "C"):
        rows.extend(
            observation(name, price, hour)
            for hour, price in enumerate([10, 10, 10, 10, 10, 12])
        )
    result = summarize_market_regime(rows, league="Standard")
    assert result["status"] == "broad_uptrend"
    assert result["up"] == 3
    assert result["categories"][0]["breadth_pct"] == 100
    assert result["categories"][0]["tracked_assets"] == 3


def test_regime_mixed_market_and_flat_assets():
    rows = []
    for name, prices in (
        ("Up", [10, 10, 10, 10, 10, 12]),
        ("Down", [10, 10, 10, 10, 10, 8]),
        ("Flat", [10, 10, 10, 10, 10, 10]),
    ):
        rows.extend(observation(name, price, hour) for hour, price in enumerate(prices))
    result = summarize_market_regime(rows, league="Standard")
    assert result["status"] == "mixed"
    assert (result["up"], result["down"], result["flat"]) == (1, 1, 1)


def test_regime_isolates_league_source_and_quote_currency():
    rows = [observation("Target", 10, hour) for hour in range(5)]
    rows += [
        observation("Target", 99, 5, league="Hardcore"),
        observation("Target", 99, 5, source="other-feed"),
        observation("Target", 99, 5, currency="Divine"),
        observation("Target", 99, 5, kind=PriceKind.ESTIMATE),
    ]
    result = summarize_market_regime(rows, league="Standard")
    assert result["tracked_assets"] == 1
    assert result["assets"][0]["change_pct"] == pytest.approx(0)


def test_regime_ignores_insufficient_and_stale_history():
    now = datetime.now(UTC)
    rows = [observation("Few", 10, hour) for hour in range(3)]
    rows += [
        MarketObservation(
            source="feed",
            league="Standard",
            item_name="Stale",
            category=MarketCategory.CURRENCY,
            price_amount=10,
            price_currency="Chaos",
            price_kind=PriceKind.LISTING,
            observed_at=now - timedelta(days=4),
        )
    ]
    result = summarize_market_regime(rows, league="Standard", now=now)
    assert result["status"] == "insufficient"
    assert result["tracked_assets"] == 0


def test_regime_validates_inputs():
    with pytest.raises(ValueError):
        summarize_market_regime([], league=" ")
    with pytest.raises(ValueError):
        summarize_market_regime([], league="Standard", max_age_hours=0)
