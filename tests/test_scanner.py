from datetime import UTC, datetime, timedelta

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.scanner import scan_price_deviations


def observation(name, price, hour, *, kind=PriceKind.LISTING, league="Standard"):
    return MarketObservation(
        source="test-feed",
        league=league,
        item_name=name,
        category=MarketCategory.UNIQUE,
        price_amount=price,
        price_currency="Divine",
        price_kind=kind,
        observed_at=datetime(2026, 12, 31, tzinfo=UTC) + timedelta(hours=hour),
    )


def test_scanner_flags_latest_price_below_prior_median():
    rows = [
        observation("Example Unique", 10, 0),
        observation("Example Unique", 11, 1),
        observation("Example Unique", 9, 2),
        observation("Example Unique", 6, 3),
    ]

    result = scan_price_deviations(rows)

    assert len(result) == 1
    assert result[0]["item_name"] == "Example Unique"
    assert result[0]["current_price_divine"] == 6
    assert result[0]["historical_median_divine"] == 10
    assert result[0]["deviation_pct"] == -40
    assert result[0]["signal"] == "below_baseline"
    assert result[0]["history_samples"] == 3


def test_scanner_does_not_mix_leagues_or_price_kinds_or_estimates():
    rows = [
        observation("Same Item", 10, 0),
        observation("Same Item", 10, 1),
        observation("Same Item", 10, 2),
        observation("Same Item", 5, 3, league="Other League"),
        observation("Same Item", 5, 4, kind=PriceKind.COMPLETED_TRADE),
        observation("Same Item", 1, 5, kind=PriceKind.ESTIMATE),
    ]

    assert scan_price_deviations(rows) == []


def test_scanner_requires_three_prior_observations_and_honors_threshold():
    rows = [
        observation("Thin History", 10, 0),
        observation("Thin History", 10, 1),
        observation("Thin History", 5, 2),
    ]

    assert scan_price_deviations(rows) == []

    rows.append(observation("Thin History", 9, 3))
    assert scan_price_deviations(rows, min_deviation_pct=15) == []
    result = scan_price_deviations(rows, min_deviation_pct=5)
    assert len(result) == 1
    assert result[0]["signal"] == "below_baseline"
