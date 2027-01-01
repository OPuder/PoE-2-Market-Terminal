from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def test_paper_wallet_api_initializes_and_books_buy_sell(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-api.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Test League",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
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
    store.save_app_settings(
        league_selection="Test League",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )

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


def test_custom_risk_limits_and_percentage_reserve_are_enforced(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-risk-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 0},
    )
    client.post("/api/paper/initialize")

    saved = client.put(
        "/api/paper/risk-settings",
        json={
            "preset": "custom",
            "reserve_mode": "percent",
            "reserve_value": 40,
            "max_position_divine": 60,
            "max_invested_divine": 90,
            "max_loss_per_position_divine": 5,
            "max_open_positions": 3,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["reserve_mode"] == "percent"
    assert saved.json()["reserve_value"] == 40

    first_buy = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Test Tablet",
            "quantity": 1,
            "unit_price": 55,
            "price_currency": "Divine",
        },
    )
    assert first_buy.status_code == 201
    assert first_buy.json()["portfolio"]["wallet"]["divine_balance"] == 45

    position_limit = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Test Tablet",
            "quantity": 1,
            "unit_price": 10,
            "price_currency": "Divine",
        },
    )
    assert position_limit.status_code == 409
    assert "maximum 60 DIV per item" in position_limit.json()["detail"]

    reserve_limit = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Another Item",
            "quantity": 1,
            "unit_price": 10,
            "price_currency": "Divine",
        },
    )
    assert reserve_limit.status_code == 409
    assert "40% of wallet value" in reserve_limit.json()["detail"]

    raised_reserve = client.put(
        "/api/paper/risk-settings",
        json={
            "preset": "custom",
            "reserve_mode": "percent",
            "reserve_value": 80,
            "max_position_divine": 60,
            "max_invested_divine": 90,
            "max_loss_per_position_divine": 5,
            "max_open_positions": 3,
        },
    )
    assert raised_reserve.status_code == 200
    portfolio = client.get("/api/paper").json()
    assert portfolio["risk_settings"]["preset"] == "custom"
    assert portfolio["risk_settings"]["max_position_divine"] == 60
    assert portfolio["wallet"]["divine_balance"] == 45
    assert any(
        "below the configured protected reserve" in warning
        for warning in portfolio["risk_warnings"]
    )


def test_paper_api_does_not_value_wallet_with_stale_fx_or_allow_currency_trade(
    tmp_path, monkeypatch
):
    store = MarketStore(tmp_path / "paper-stale-fx-api.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Test League",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 1000},
    )
    client.post("/api/paper/initialize")
    store.add_observation(
        MarketObservation(
            source="old market feed",
            league="Test League",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.001,
            price_currency="Divine",
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=datetime.now(UTC) - timedelta(hours=25),
        )
    )

    portfolio = client.get("/api/paper").json()
    assert portfolio["rates"] == {"divine": 1.0}
    assert portfolio["summary"]["cash_divine"] is None
    assert portfolio["summary"]["equity_at_cost_divine"] is None

    rejected = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Stale FX item",
            "quantity": 1,
            "unit_price": 100,
            "price_currency": "Chaos",
        },
    )
    assert rejected.status_code == 409
    assert "exchange rate" in rejected.json()["detail"].casefold()
    assert store.get_paper_wallet()["chaos_balance"] == 1000
    assert store.paper_positions() == []
    assert store.paper_transactions() == []


def test_paper_api_restores_wallet_valuation_and_trading_with_fresh_fx(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-fresh-fx-api.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Test League",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 1000},
    )
    client.post("/api/paper/initialize")
    store.add_observation(
        MarketObservation(
            source="fresh market feed",
            league="Test League",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.0015,
            price_currency="Divine",
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=datetime.now(UTC) - timedelta(hours=1),
        )
    )

    portfolio = client.get("/api/paper").json()
    assert portfolio["rates"]["chaos"] == 0.0015
    assert portfolio["summary"]["cash_divine"] == 101.5
    assert portfolio["summary"]["equity_at_cost_divine"] == 101.5

    bought = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Fresh FX item",
            "quantity": 1,
            "unit_price": 100,
            "price_currency": "Chaos",
        },
    )
    assert bought.status_code == 201
    assert bought.json()["trade"]["total_divine"] == 0.15
    transaction = bought.json()["portfolio"]["transactions"][0]
    assert transaction["fx_source"] == "fresh market feed"
    assert transaction["fx_price_kind"] == "completed_trade"
    assert transaction["fx_observed_at"] is not None
    assert transaction["fx_league"] == "Test League"
    assert bought.json()["portfolio"]["fx_rate_evidence"]["chaos"]["source"] == "fresh market feed"
    assert bought.json()["portfolio"]["wallet"]["chaos_balance"] == 900
    assert bought.json()["portfolio"]["summary"]["cash_divine"] == 101.35


def test_paper_position_mark_uses_only_fresh_active_league_observations(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-league-freshness.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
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
            "item_name": "League Scoped Unique",
            "quantity": 1,
            "unit_price": 5,
            "price_currency": "Divine",
        },
    )
    assert bought.status_code == 201

    now = datetime.now(UTC)
    observations = [
        ("other league", "Hardcore", PriceKind.LISTING, 100, now),
        ("stale", "Standard", PriceKind.COMPLETED_TRADE, 500, now - timedelta(days=3)),
        ("future", "Standard", PriceKind.LISTING, 900, now + timedelta(minutes=10)),
        ("estimate", "Standard", PriceKind.ESTIMATE, 1000, now),
    ]
    for source, league, kind, price, observed_at in observations:
        store.add_observation(
            MarketObservation(
                source=source,
                league=league,
                item_name="League Scoped Unique",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                divine_value=price,
                price_kind=kind,
                observed_at=observed_at,
            )
        )

    unpriced = client.get("/api/paper").json()
    assert unpriced["positions"][0]["market_price_divine"] is None
    assert unpriced["positions"][0]["unrealized_pnl_divine"] is None
    assert unpriced["summary"]["unrealized_pnl_divine"] is None

    store.add_observation(
        MarketObservation(
            source="fresh active listing",
            league="Standard",
            item_name="League Scoped Unique",
            category=MarketCategory.UNIQUE,
            price_amount=7,
            price_currency="Divine",
            divine_value=7,
            price_kind=PriceKind.LISTING,
            observed_at=now - timedelta(hours=1),
        )
    )
    store.add_observation(
        MarketObservation(
            source="fresh active completed trade",
            league="Standard",
            item_name="League Scoped Unique",
            category=MarketCategory.UNIQUE,
            price_amount=6,
            price_currency="Divine",
            divine_value=6,
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=now - timedelta(minutes=30),
        )
    )
    priced = client.get("/api/paper").json()
    position = priced["positions"][0]
    assert position["market_price_divine"] == 6
    assert position["market_price_kind"] == "completed_trade"
    assert position["market_price_league"] == "Standard"
    assert position["market_price_quote_currency"] == "Divine"
    assert position["market_price_age_hours"] == 0.5
    assert position["unrealized_pnl_divine"] == 1


def test_paper_wallet_fx_rates_are_scoped_to_active_league(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-fx-league.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 1000},
    )
    client.post("/api/paper/initialize")
    for league, rate in (("Hardcore", 0.02), ("Standard", 0.01)):
        store.add_observation(
            MarketObservation(
                source=f"{league} currency feed",
                league=league,
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=rate,
                price_currency="Divine",
                divine_value=rate,
                price_kind=PriceKind.COMPLETED_TRADE,
            )
        )
    portfolio = client.get("/api/paper").json()
    assert portfolio["rates"]["chaos"] == 0.01
    assert portfolio["summary"]["cash_divine"] == 110



def test_paper_wallet_never_mixes_fx_sources_or_price_kinds(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "paper-fx-source-consistency.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Test League",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 10, "chaos_orbs": 1000},
    )
    client.post("/api/paper/initialize")
    now = datetime.now(UTC)
    observations = [
        ("Provider A", "Exalted Orb", 0.02, PriceKind.COMPLETED_TRADE, now - timedelta(minutes=5)),
        ("Provider B", "Chaos Orb", 0.001, PriceKind.COMPLETED_TRADE, now - timedelta(minutes=1)),
        ("Provider A", "Chaos Orb", 0.003, PriceKind.LISTING, now),
        ("Provider A", "Exalted Orb", 0.04, PriceKind.LISTING, now),
    ]
    for source, name, rate, kind, observed_at in observations:
        store.add_observation(
            MarketObservation(
                source=source,
                league="Test League",
                item_name=name,
                category=MarketCategory.CURRENCY,
                price_amount=rate,
                price_currency="Divine",
                divine_value=rate,
                price_kind=kind,
                observed_at=observed_at,
            )
        )

    portfolio = client.get("/api/paper").json()
    evidence = portfolio["fx_rate_evidence"]
    assert evidence["exalted"]["source"] == "Provider A"
    assert evidence["chaos"]["source"] == "Provider A"
    assert evidence["exalted"]["price_kind"] == "listing"
    assert evidence["chaos"]["price_kind"] == "listing"
    assert portfolio["rates"]["exalted"] == 0.04
    assert portfolio["rates"]["chaos"] == 0.003
    assert portfolio["summary"]["cash_divine"] == 104.0

    # Remove Provider A's listing evidence: completed trades from A and B
    # must not be combined into one apparently complete wallet valuation.
    with store._connect() as connection:
        connection.execute(
            "DELETE FROM market_observations WHERE source = ? AND price_kind = ?",
            ("Provider A", PriceKind.LISTING.value),
        )
    incomplete = client.get("/api/paper").json()
    evidence = incomplete["fx_rate_evidence"]
    assert len(evidence.keys() - {"divine"}) == 1
    assert incomplete["summary"]["cash_divine"] is None
