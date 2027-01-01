from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.mod_valuation import ModComboObservation
from poe2_market_terminal.price_check import CandidateReviewRequest, review_candidate


def _market_observation(price, kind=PriceKind.LISTING, *, mods=None, hours=1):
    return MarketObservation(
        source="review fixture",
        league="Standard",
        item_name="Doom Grip",
        category=MarketCategory.RARE,
        price_amount=price,
        price_currency="Divine",
        item_base="Expert Ring",
        item_family="equipment",
        mods=mods if mods is not None else ["Life", "Fire Resistance"],
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=hours),
    )


def _mod_observation(price, kind=PriceKind.LISTING, *, mods=None, hours=1):
    return ModComboObservation(
        source="mod review fixture",
        league="Standard",
        item_base="Expert Ring",
        item_name="Doom Grip",
        item_family="equipment",
        mods=mods if mods is not None else ["Life", "Fire Resistance"],
        price_amount=price,
        price_currency="Divine",
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=hours),
    )


def _request(**overrides):
    values = {
        "item_name": "Current Doom Grip",
        "item_base": "Expert Ring",
        "league": "Standard",
        "price_amount": 7,
        "price_currency": "Divine",
        "item_family": "equipment",
        "mods": ["Fire Resistance", "Life"],
    }
    values.update(overrides)
    return CandidateReviewRequest(**values)


def test_candidate_review_joins_sniper_exact_mod_evidence_and_profit_scenario():
    market = [
        _market_observation(10),
        _market_observation(11, hours=2),
        _market_observation(9, hours=3),
        _market_observation(8, PriceKind.COMPLETED_TRADE, hours=4),
    ]
    mods = [
        _mod_observation(12),
        _mod_observation(14, hours=2),
        _mod_observation(10, PriceKind.COMPLETED_TRADE, hours=3),
        _mod_observation(99, mods=["Life"], hours=1),
        _mod_observation(88, hours=72),
        _mod_observation(77, PriceKind.ESTIMATE, hours=1),
    ]

    result = review_candidate(
        _request(
            sale_price=10,
            sale_currency="divine",
            sale_price_basis="completed_trade",
            fee_pct=10,
            fixed_fee_sale_currency=0,
        ),
        market,
        mods,
        {"divine": 1.0},
    )

    assert result["sniper"]["verdict"] == "potentially_underpriced"
    assert result["mod_intelligence"]["sample_count"] == 3
    rows = result["mod_intelligence"]["matches"]
    assert {row["price_kind"] for row in rows} == {"listing", "completed_trade"}
    listing = next(row for row in rows if row["price_kind"] == "listing")
    assert listing["sample_count"] == 2
    assert listing["median_divine"] == 13
    assert result["profit_scenario"]["gross_profit_per_item_divine"] == 3
    assert result["profit_scenario"]["net_profit_per_item_divine"] == 2
    assert result["automatic_trading"] is False


def test_candidate_review_does_not_invent_mod_value_or_net_profit():
    result = review_candidate(
        _request(sale_price=9),
        [],
        [_mod_observation(100, hours=90)],
        {"divine": 1.0},
    )

    assert result["sniper"]["verdict"] == "insufficient_history"
    assert result["mod_intelligence"]["matches"] == []
    assert result["profit_scenario"]["gross_profit_per_item_divine"] == 2
    assert result["profit_scenario"]["net_profit_per_item_divine"] is None
    assert result["profit_scenario"]["fee_status"] == "incomplete"


def test_candidate_review_api_reads_both_histories_and_fresh_fx(tmp_path, monkeypatch):
    from poe2_market_terminal import main
    from poe2_market_terminal.storage import MarketStore

    store = MarketStore(tmp_path / "candidate-review.db")
    monkeypatch.setattr(main, "store", store)
    store.add_observation(_market_observation(10))
    store.add_mod_observation(_mod_observation(12))
    monkeypatch.setattr(
        store,
        "get_currency_rates",
        lambda max_age_hours=24, league=None: {"divine": 1.0},
    )

    response = TestClient(main.app).post(
        "/api/price-check/review",
        json={
            "item_name": "Current Doom Grip",
            "item_base": "Expert Ring",
            "league": "Standard",
            "price_amount": 7,
            "price_currency": "Divine",
            "item_family": "equipment",
            "mods": ["Life", "Fire Resistance"],
            "sale_price": 10,
            "sale_currency": "divine",
            "sale_price_basis": "completed_trade",
            "fee_pct": 0,
            "fixed_fee_sale_currency": 0,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["candidate"]["item_base"] == "Expert Ring"
    assert payload["mod_intelligence"]["sample_count"] == 1
    assert payload["profit_scenario"]["net_profit_per_item_divine"] == 3
