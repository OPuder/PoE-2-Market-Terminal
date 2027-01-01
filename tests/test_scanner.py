from datetime import UTC, datetime, timedelta

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.scanner import scan_price_deviations


def observation(
    name,
    price,
    hour,
    *,
    kind=PriceKind.LISTING,
    league="Standard",
    item_base=None,
    item_family=None,
    tier=None,
    mods=None,
    volume=None,
    source="test-feed",
):
    return MarketObservation(
        source=source,
        league=league,
        item_name=name,
        item_base=item_base,
        item_family=item_family,
        tier=tier,
        mods=mods or [],
        volume_primary_value=volume,
        category=MarketCategory.UNIQUE,
        price_amount=price,
        price_currency="Divine",
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=max(0, 4 - hour)),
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
    assert result[0]["current_price_amount"] == 6
    assert result[0]["historical_median_divine"] == 10
    assert result[0]["deviation_pct"] == -40
    assert result[0]["signal"] == "below_baseline"
    assert result[0]["history_samples"] == 3
    assert result[0]["potential_discount_divine"] == 4
    assert result[0]["quality_score"] > 0
    assert result[0]["action"] in {"BUY WATCH", "WATCH"}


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


def test_scanner_keeps_exact_family_tier_and_modifier_combinations_separate():
    rows = [
        observation("Tablet", 10, 0, item_base="Tablet", item_family="tablet", tier=5, mods=["A"]),
        observation("Tablet", 10, 1, item_base="Tablet", item_family="tablet", tier=5, mods=["A"]),
        observation("Tablet", 10, 2, item_base="Tablet", item_family="tablet", tier=5, mods=["A"]),
        observation("Tablet", 2, 3, item_base="Tablet", item_family="tablet", tier=10, mods=["A"]),
    ]

    assert scan_price_deviations(rows) == []


def test_scanner_uses_volume_as_quality_hint_but_not_profit():
    rows = [
        observation("High Volume Unique", 10, 0, volume=50000),
        observation("High Volume Unique", 10, 1, volume=50000),
        observation("High Volume Unique", 10, 2, volume=50000),
        observation("High Volume Unique", 6, 3, volume=50000),
    ]

    result = scan_price_deviations(rows)

    assert len(result) == 1
    assert result[0]["reported_volume_primary"] == 50000
    assert result[0]["volume_currency"] is None
    assert result[0]["potential_discount_divine"] == 4


def test_scanner_does_not_mix_different_sources_for_the_same_item():
    rows = [observation("Same Unique", 10, hour, source="poe.ninja") for hour in range(3)]
    rows.append(observation("Same Unique", 6, 3, source="manual listing"))

    assert scan_price_deviations(rows) == []


def test_scanner_ignores_non_finite_and_future_observations():
    rows = [observation("Invalid Quote", 10, hour) for hour in range(3)]
    rows.append(observation("Invalid Quote", float("inf"), 3))
    rows.append(
        observation("Future Quote", 6, 3).model_copy(
            update={"observed_at": datetime.now(UTC) + timedelta(days=1)}
        )
    )
    rows.extend(observation("Future Quote", 10, hour) for hour in range(3))

    assert scan_price_deviations(rows) == []


def test_scanner_uses_exact_item_identity_when_category_metadata_differs():
    rows = [observation("Same Item", 10, hour) for hour in range(3)]
    rows.append(observation("Same Item", 6, 3).model_copy(update={"category": MarketCategory.RARE}))

    result = scan_price_deviations(rows)

    assert len(result) == 1
    assert result[0]["current_price_divine"] == 6
    assert result[0]["historical_median_divine"] == 10



def test_scanner_rejects_stale_latest_quotes_and_limits_history_to_seven_days():
    now = datetime.now(UTC)
    stale_rows = [
        observation("Stale Unique", price, hour).model_copy(
            update={"observed_at": now - timedelta(days=4) + timedelta(minutes=hour)}
        )
        for hour, price in enumerate([10, 11, 9, 6])
    ]
    assert scan_price_deviations(stale_rows) == []

    old_history = [
        observation("Old Baseline Unique", price, hour).model_copy(
            update={"observed_at": now - timedelta(days=10) + timedelta(minutes=hour)}
        )
        for hour, price in enumerate([10, 11, 9])
    ]
    old_history.append(
        observation("Old Baseline Unique", 6, 3).model_copy(
            update={"observed_at": now - timedelta(hours=1)}
        )
    )
    assert scan_price_deviations(old_history) == []


def test_scanner_separates_quote_currency_and_exchange_type_histories():
    rows = [observation("Same Currency", 10, hour) for hour in range(3)]
    rows.append(
        observation("Same Currency", 6, 3).model_copy(
            update={"price_currency": "Chaos", "divine_value": 6}
        )
    )
    assert scan_price_deviations(rows) == []

    exchange_rows = [
        observation("Same Exchange", 10, hour).model_copy(
            update={"exchange_type": "Currency"}
        )
        for hour in range(3)
    ]
    exchange_rows.append(
        observation("Same Exchange", 6, 3).model_copy(
            update={"exchange_type": "Fragments"}
        )
    )
    assert scan_price_deviations(exchange_rows) == []


def test_scanner_validates_maximum_age():
    rows = [observation("Age", 10, hour) for hour in range(4)]
    try:
        scan_price_deviations(rows, max_age_hours=0)
    except ValueError as exc:
        assert "max_age_hours" in str(exc)
    else:
        raise AssertionError("Expected invalid maximum age to be rejected.")
