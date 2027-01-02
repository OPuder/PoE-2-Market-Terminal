from datetime import UTC, datetime, timedelta

import pytest

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.price_scenarios import summarize_price_scenarios


def obs(
    name,
    price,
    index,
    *,
    source="feed",
    quote="Divine",
    kind=PriceKind.LISTING,
    league="Standard",
    now=None,
):
    current = now or datetime.now(UTC)
    return MarketObservation(
        source=source,
        league=league,
        item_name=name,
        category=MarketCategory.CURRENCY,
        price_amount=price,
        price_currency=quote,
        price_kind=kind,
        observed_at=current - timedelta(hours=5 - index),
    )


def test_scenarios_report_empirical_quantiles_without_forecast_claim():
    now = datetime.now(UTC)
    rows = [obs("Chaos Orb", value, i, now=now) for i, value in enumerate([10, 11, 10, 12, 12, 15])]
    result = summarize_price_scenarios(rows, league="Standard", now=now)
    scenario = result["scenarios"][0]
    assert scenario["observations"] == 6
    assert scenario["change_intervals"] == 5
    assert scenario["latest_price"] == 15
    assert scenario["p10_change_pct"] <= scenario["median_change_pct"] <= scenario["p90_change_pct"]
    assert "not forecasts" in result["limitations"][0].lower()


def test_scenarios_keep_price_kinds_sources_quotes_and_leagues_separate():
    now = datetime.now(UTC)
    rows = [obs("Chaos Orb", 10 + i, i, now=now) for i in range(6)]
    rows += [obs("Chaos Orb", 100 + i, i, source="other", now=now) for i in range(6)]
    rows += [obs("Chaos Orb", 200 + i, i, quote="Exalted", now=now) for i in range(6)]
    rows += [
        obs("Chaos Orb", 300 + i, i, kind=PriceKind.COMPLETED_TRADE, now=now)
        for i in range(6)
    ]
    rows += [obs("Chaos Orb", 400 + i, i, league="Hardcore", now=now) for i in range(6)]
    result = summarize_price_scenarios(rows, league="Standard", now=now)
    assert len(result["scenarios"]) == 4
    assert {row["price_kind"] for row in result["scenarios"]} == {"listing", "completed_trade"}


def test_scenarios_exclude_stale_and_thin_series_and_duplicate_timestamps():
    now = datetime.now(UTC)
    rows = [obs("Thin", 10 + i, i, now=now) for i in range(3)]
    rows += [
        MarketObservation(
            source="feed",
            league="Standard",
            item_name="Stale",
            category=MarketCategory.CURRENCY,
            price_amount=10 + i,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
            observed_at=now - timedelta(days=10) + timedelta(hours=i),
        )
        for i in range(6)
    ]
    assert summarize_price_scenarios(rows, league="Standard", now=now)["scenarios"] == []


def test_scenarios_validate_parameters():
    with pytest.raises(ValueError):
        summarize_price_scenarios([], league=" ")
    with pytest.raises(ValueError):
        summarize_price_scenarios([], league="Standard", min_samples=3)
    with pytest.raises(ValueError):
        summarize_price_scenarios([], league="Standard", limit=0)
