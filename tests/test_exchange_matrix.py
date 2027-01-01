import math
from datetime import UTC, datetime, timedelta

import pytest

from poe2_market_terminal.exchange_matrix import build_exchange_matrix
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind


def observation(
    name: str,
    value: float,
    *,
    hour: int = 0,
    source: str = "poe.ninja economy API",
    quote: str = "Divine Orb",
    league: str = "Standard",
    kind: PriceKind = PriceKind.LISTING,
    category: MarketCategory = MarketCategory.CURRENCY,
    now: datetime | None = None,
) -> MarketObservation:
    current = now or datetime.now(UTC)
    return MarketObservation(
        source=source,
        league=league,
        item_name=name,
        category=category,
        price_amount=value,
        price_currency=quote,
        price_kind=kind,
        observed_at=current - timedelta(hours=hour),
    )


def test_exchange_matrix_calculates_both_directions_from_shared_quote():
    now = datetime.now(UTC)
    rows = [
        observation("Exalted Orb", 0.18, now=now),
        observation("Chaos Orb", 0.01, now=now),
        observation("Divine Orb", 1.0, now=now),
    ]

    result = build_exchange_matrix(rows, league="Standard", now=now)

    forward = next(
        pair
        for pair in result["pairs"]
        if pair["from_currency"] == "Exalted Orb" and pair["to_currency"] == "Chaos Orb"
    )
    reverse = next(
        pair
        for pair in result["pairs"]
        if pair["from_currency"] == "Chaos Orb" and pair["to_currency"] == "Exalted Orb"
    )
    assert forward["rate"] == pytest.approx(18)
    assert reverse["rate"] == pytest.approx(1 / 18)
    assert forward["quote_currency"] == "Divine Orb"
    assert forward["executable"] is False
    assert forward["route"] == "Shared quote: Divine Orb"


def test_exchange_matrix_does_not_mix_sources_quote_currencies_or_leagues():
    now = datetime.now(UTC)
    rows = [
        observation("Exalted Orb", 0.18, now=now),
        observation("Chaos Orb", 0.01, now=now),
        observation("Mirror Shard", 0.5, source="manual listing", now=now),
        observation("Fracturing Orb", 0.4, quote="Chaos Orb", now=now),
        observation("Ancient Orb", 0.2, league="Hardcore", now=now),
        observation("Regal Orb", 0.03, kind=PriceKind.ESTIMATE, now=now),
        observation("Unique Item", 5, category=MarketCategory.UNIQUE, now=now),
    ]

    result = build_exchange_matrix(rows, league="Standard", now=now)

    names = {pair["from_currency"] for pair in result["pairs"]}
    assert names == {
        "Exalted Orb",
        "Chaos Orb",
        "Divine Orb",
        "Mirror Shard",
        "Fracturing Orb",
    }
    assert result["pair_count"] == 10
    assert not any(
        pair["from_currency"] == "Exalted Orb"
        and pair["to_currency"] in {"Mirror Shard", "Fracturing Orb"}
        for pair in result["pairs"]
    )


def test_exchange_matrix_uses_latest_observation_and_reports_history_count():
    now = datetime.now(UTC)
    rows = [
        observation("Exalted Orb", 0.2, hour=3, now=now),
        observation("Exalted Orb", 0.18, hour=1, now=now),
        observation("Chaos Orb", 0.01, hour=1, now=now),
    ]

    result = build_exchange_matrix(rows, league="Standard", now=now)
    pair = next(pair for pair in result["pairs"] if pair["from_currency"] == "Exalted Orb")
    assert pair["from_quote_value"] == pytest.approx(0.18)
    assert pair["sample_count"] == 1
    assert pair["confidence"] == "low"


def test_exchange_matrix_excludes_stale_observations_and_validates_inputs():
    now = datetime.now(UTC)
    rows = [
        observation("Exalted Orb", 0.18, hour=48, now=now),
        observation("Chaos Orb", 0.01, hour=48, now=now),
    ]
    assert build_exchange_matrix(rows, league="Standard", now=now)["pairs"] == []
    with pytest.raises(ValueError):
        build_exchange_matrix([], league="Standard", max_age_hours=0)


def test_exchange_matrix_rejects_invalid_result_limit():
    with pytest.raises(ValueError):
        build_exchange_matrix([], league="Standard", limit=0)


def test_exchange_matrix_compares_currency_and_catalyst_types():
    now = datetime.now(UTC)
    rows = [
        observation("Exalted Orb", 0.18, now=now),
        observation("Catalyst of Quality", 0.02, now=now).model_copy(
            update={"category": MarketCategory.EXCHANGE, "exchange_type": "Breach"}
        ),
    ]

    result = build_exchange_matrix(rows, league="Standard", now=now)
    pair = next(
        pair
        for pair in result["pairs"]
        if pair["from_currency"] == "Exalted Orb" and pair["to_currency"] == "Catalyst of Quality"
    )
    assert pair["rate"] == pytest.approx(9)
    assert pair["to_exchange_type"] == "Breach"
    primary_rate = next(
        pair
        for pair in result["pairs"]
        if pair["from_currency"] == "Catalyst of Quality" and pair["to_currency"] == "Divine Orb"
    )
    assert primary_rate["rate"] == pytest.approx(0.02)


def test_exchange_matrix_ignores_non_finite_quotes():
    now = datetime.now(UTC)
    rows = [
        observation("Chaos Orb", 0.01, now=now),
        observation("Exalted Orb", float("inf"), now=now),
    ]

    result = build_exchange_matrix(rows, league="Standard", now=now)

    assert result["pairs"]
    assert all(
        pair["from_currency"] != "Exalted Orb" and pair["to_currency"] != "Exalted Orb"
        for pair in result["pairs"]
    )
    assert all(math.isfinite(pair["rate"]) for pair in result["pairs"])
