from datetime import UTC, datetime, timedelta

import pytest

from poe2_market_terminal.currency_pulse import scan_currency_pulse
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind


def row(
    name: str,
    price: float,
    hour: int,
    *,
    category=MarketCategory.CURRENCY,
    kind=PriceKind.LISTING,
    league="Standard",
):
    return MarketObservation(
        source="test-exchange-feed",
        league=league,
        item_name=name,
        category=category,
        price_amount=price,
        price_currency="Chaos",
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=8 - hour),
    )


def test_currency_pulse_flags_discount_after_price_stabilizes():
    prices = [10, 10, 10, 10, 10, 10, 8]
    results = scan_currency_pulse(
        [row("Example Catalyst", price, hour) for hour, price in enumerate(prices)],
        league="Standard",
    )

    assert len(results) == 1
    signal = results[0]
    assert signal["item_name"] == "Example Catalyst"
    assert signal["signal"] == "buy_watch"
    assert signal["deviation_pct"] == -20
    assert signal["momentum_pct"] == 0
    assert signal["quote_currency"] == "Chaos"


def test_currency_pulse_flags_sell_watch_after_rally_stalls():
    prices = [8, 8, 8, 8, 8, 8, 10]
    results = scan_currency_pulse(
        [row("Fracturing Orb", price, hour) for hour, price in enumerate(prices)],
        league="Standard",
    )

    assert results[0]["signal"] == "sell_watch"
    assert results[0]["deviation_pct"] == pytest.approx(25)


def test_currency_pulse_waits_when_discount_is_still_falling():
    prices = [10, 10, 10, 9, 8, 7, 5]
    results = scan_currency_pulse(
        [row("Example Currency", price, hour) for hour, price in enumerate(prices)],
        league="Standard",
    )

    assert results[0]["signal"] == "wait_for_stabilization"


def test_currency_pulse_excludes_wrong_league_estimates_stale_and_non_currency():
    now = datetime.now(UTC)
    rows = [
        MarketObservation(
            source="test",
            league="Standard",
            item_name="Target",
            category=MarketCategory.CURRENCY,
            price_amount=10,
            price_currency="Chaos",
            price_kind=PriceKind.LISTING,
            observed_at=now - timedelta(hours=hour),
        )
        for hour in range(8)
    ]
    rows.extend(
        [
            row("Target", 1, 0, league="Hardcore"),
            row("Target", 1, 0, kind=PriceKind.ESTIMATE),
            row("Unique Item", 1, 0, category=MarketCategory.UNIQUE),
        ]
    )

    result = scan_currency_pulse(rows, league="Standard", now=now)
    assert len(result) == 1
    assert result[0]["item_name"] == "Target"


def test_currency_pulse_validates_thresholds_and_requires_enough_history():
    with pytest.raises(ValueError):
        scan_currency_pulse([], league="Standard", min_change_pct=100)
    with pytest.raises(ValueError):
        scan_currency_pulse([], league="Standard", min_samples=3)
    assert scan_currency_pulse([row("Too New", 1, 0)], league="Standard") == []



def test_currency_pulse_includes_exchange_category_items():
    catalyst = row(
        "Catalyst of Quality",
        0.02,
        0,
        category=MarketCategory.EXCHANGE,
    ).model_copy(update={"exchange_type": "Breach"})
    results = scan_currency_pulse(
        [row("Catalyst of Quality", price, hour) for hour, price in enumerate([0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.02])]
        + [catalyst],
        league="Standard",
    )

    assert results
    assert results[0]["exchange_type"] == "Breach"
