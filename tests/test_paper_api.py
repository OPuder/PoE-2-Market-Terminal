from fastapi.testclient import TestClient

from poe2_market_terminal import main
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
