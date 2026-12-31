from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def test_paper_wallet_api_initializes_and_books_buy_sell(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    profile = client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 500, "chaos_orbs": 5000},
    )
    assert profile.status_code == 200

    initialized = client.post("/api/paper/initialize")
    assert initialized.status_code == 200
    assert initialized.json()["wallet"]["divine_balance"] == 100

    # Reserve validation requires observed Divine conversion rates for the
    # nonzero Exalted and Chaos balances copied into the paper wallet.
    for name, rate in (("Exalted Orb", 0.02), ("Chaos Orb", 0.0002)):
        store.add_observation(
            MarketObservation(
                source="test market feed",
                league="Test League",
                item_name=name,
                category=MarketCategory.CURRENCY,
                price_amount=rate,
                price_currency="Divine",
                divine_value=rate,
                price_kind=PriceKind.LISTING,
            )
        )

    bought = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Test Unique",
            "quantity": 1,
            "unit_price": 5,
            "price_currency": "Divine",
        },
    )
    assert bought.status_code == 201
    assert bought.json()["portfolio"]["wallet"]["divine_balance"] == 95

    sold = client.post(
        "/api/paper/trades",
        json={
            "action": "sell",
            "item_name": "Test Unique",
            "quantity": 1,
            "unit_price": 7,
            "price_currency": "Divine",
        },
    )
    assert sold.status_code == 201
    assert sold.json()["trade"]["realized_pnl_divine"] == 2
    assert sold.json()["portfolio"]["summary"]["realized_pnl_divine"] == 2
    assert sold.json()["portfolio"]["positions"] == []
    assert store.get_player_profile()["divine_orbs"] == 100


def test_paper_wallet_requires_saved_stash_before_initialization(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "empty.db"))
    response = TestClient(main.app).post("/api/paper/initialize")

    assert response.status_code == 409
    assert "Set your real currency stash" in response.json()["detail"]


def test_paper_positions_receive_live_market_mark_and_unrealized_pnl(tmp_path, monkeypatch):

    store = MarketStore(tmp_path / "paper-mark-to-market.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 0},
    )
    client.post("/api/paper/initialize")
    bought = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Test Unique",
            "quantity": 2,
            "unit_price": 5,
            "price_currency": "Divine",
        },
    )
    assert bought.status_code == 201

    store.add_observation(
        MarketObservation(
            source="poe.ninja economy API",
            league="Test League",
            item_name="Test Unique",
            category=MarketCategory.UNIQUE,
            price_amount=7,
            price_currency="Divine",
            divine_value=7,
            price_kind=PriceKind.LISTING,
        )
    )
    store.add_observation(
        MarketObservation(
            source="Manual estimate",
            league="Test League",
            item_name="Test Unique",
            category=MarketCategory.UNIQUE,
            price_amount=99,
            price_currency="Divine",
            divine_value=99,
            price_kind=PriceKind.ESTIMATE,
        )
    )

    portfolio = client.get("/api/paper").json()
    position = portfolio["positions"][0]
    assert position["market_price_divine"] == 7
    assert position["market_value_divine"] == 14
    assert position["unrealized_pnl_divine"] == 4
    assert position["market_price_source"] == "poe.ninja economy API"
    assert position["market_price_kind"] == "listing"
    assert position["market_price_league"] == "Test League"
    assert position["market_price_observed_at"] is not None
    assert portfolio["summary"]["unrealized_pnl_divine"] == 4
