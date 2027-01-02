from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.config import RiskProfile, Settings
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.mod_valuation import ModComboObservation
from poe2_market_terminal.storage import MarketStore
from poe2_market_terminal.worker import MarketBackgroundWorker


def test_verified_price_check_flows_into_scanner_mod_intelligence_and_paper_portfolio(
    tmp_path, monkeypatch
):
    store = MarketStore(tmp_path / "feature-integration.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    now = datetime.now(UTC)
    item_name = "Expert Bow of Precision"
    item_base = "Expert Bow"
    mods = ["Attack Speed", "+2 Projectile Skills"]

    # Three prior comparable snapshots establish the scanner baseline.
    for hours_ago, price in ((3, 10), (2, 11), (1, 9)):
        store.add_observation(
            MarketObservation(
                source="Exiled-style ingame price check (user verified)",
                league="Standard",
                item_name=item_name,
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base=item_base,
                item_family="equipment",
                mods=mods,
                price_kind=PriceKind.LISTING,
                observed_at=now - timedelta(hours=hours_ago),
            )
        )

    # The paper wallet and a buy are established before the verified market quote.
    profile = client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 0},
    )
    assert profile.status_code == 200
    assert client.post("/api/paper/initialize").status_code == 200
    bought = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": item_name,
            "quantity": 1,
            "unit_price": 8,
            "price_currency": "Divine",
        },
    )
    assert bought.status_code == 201

    # This is the same API used by the Price Checker after the user verifies a listing.
    saved = client.post(
        "/api/price-check/observations",
        json={
            "item_name": item_name,
            "item_base": item_base,
            "league": "Standard",
            "price_amount": 6,
            "price_currency": "Divine",
            "source_id": "verified-listing-001",
            "mods": mods,
            "item_family": "equipment",
        },
    )
    assert saved.status_code == 201
    assert saved.json()["observation"]["price_kind"] == "listing"

    # An estimate must not override a verified listing in the scanner or portfolio.
    store.add_observation(
        MarketObservation(
            source="Manual estimate",
            league="Standard",
            item_name=item_name,
            category=MarketCategory.RARE,
            price_amount=99,
            price_currency="Divine",
            item_base=item_base,
            item_family="equipment",
            mods=mods,
            price_kind=PriceKind.ESTIMATE,
            observed_at=now + timedelta(minutes=1),
        )
    )

    scanner = client.get("/api/scanner/opportunities?min_deviation_pct=15")
    assert scanner.status_code == 200
    opportunity = next(
        row for row in scanner.json()["opportunities"] if row["item_name"] == item_name
    )
    assert opportunity["signal"] == "below_baseline"
    assert opportunity["current_price_divine"] == 6
    assert opportunity["historical_median_divine"] == 10
    assert opportunity["deviation_pct"] == -40

    valuations = client.get("/api/mods/valuations").json()
    combo = next(row for row in valuations if row["item_base"] == item_base)
    assert combo["mods"] == sorted(mods, key=str.casefold)
    assert combo["sample_count"] == 1
    assert combo["median_divine"] == 6

    portfolio = client.get("/api/paper").json()
    position = next(row for row in portfolio["positions"] if row["item_name"] == item_name)
    assert position["market_price_divine"] == 6
    assert position["market_price_kind"] == "listing"
    assert position["market_price_source"] == "Exiled-style ingame price check (user verified)"
    assert position["unrealized_pnl_divine"] == -2
    assert portfolio["summary"]["unrealized_pnl_divine"] == -2


def test_worker_snapshot_flows_into_scanner_and_mod_intelligence_api(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "worker-feature-flow.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    now = datetime.now(UTC)
    item_name = "Expert Crossbow of Ruin"
    item_base = "Expert Crossbow"
    mods = ["Attack Speed", "+4 to Projectile Skills"]

    class SnapshotClient:
        def collect(self, league):
            observations = [
                MarketObservation(
                    source="poe.ninja economy API",
                    league=league,
                    item_name=item_name,
                    category=MarketCategory.RARE,
                    price_amount=price,
                    price_currency="Divine",
                    item_base=item_base,
                    item_family="equipment",
                    mods=mods,
                    price_kind=PriceKind.LISTING,
                    observed_at=now - timedelta(hours=hours_ago),
                )
                for hours_ago, price in ((3, 10), (2, 11), (1, 9), (0, 6))
            ]
            combinations = [
                ModComboObservation(
                    source="poe.ninja economy API",
                    league=league,
                    item_base=item_base,
                    item_name=item_name,
                    item_family="equipment",
                    mods=mods,
                    price_amount=6,
                    price_currency="Divine",
                    divine_value=6,
                    price_kind=PriceKind.LISTING,
                    observed_at=now,
                )
            ]
            return observations, combinations, {"UniqueWeapons": 4}

    settings = Settings(
        data_dir=tmp_path,
        database_path=tmp_path / "worker-feature-flow.db",
        league="Standard",
        refresh_seconds=3600,
        risk=RiskProfile(),
    )
    worker = MarketBackgroundWorker(store, settings, SnapshotClient)

    result = worker.run_once()

    assert result["market_observations_added"] == 4
    assert result["mod_combinations_added"] == 1
    assert store.count() == 4
    assert store.mod_observation_count() == 1

    scanner = client.get("/api/scanner/opportunities?min_deviation_pct=15")
    assert scanner.status_code == 200
    opportunity = next(
        row for row in scanner.json()["opportunities"] if row["item_name"] == item_name
    )
    assert opportunity["current_price_divine"] == 6
    assert opportunity["historical_median_divine"] == 10
    assert opportunity["deviation_pct"] == -40

    valuations_response = client.get("/api/mods/valuations")
    assert valuations_response.status_code == 200
    valuation = next(row for row in valuations_response.json() if row["item_base"] == item_base)
    assert valuation["sample_count"] == 1
    assert valuation["median_divine"] == 6

    regime_response = client.get("/api/market/regime?league=Standard")
    assert regime_response.status_code == 200
    regime = regime_response.json()
    assert regime["tracked_assets"] == 1
    assert regime["status"] == "broad_downtrend"
    regime_asset = next(row for row in regime["assets"] if row["item_name"] == item_name)
    assert regime_asset["latest_price"] == 6
    assert regime_asset["baseline_price"] == 10
    assert regime_asset["change_pct"] == -40
    assert regime_asset["direction"] == "down"


def test_selected_league_filters_scanner_and_mod_intelligence_apis(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "league-filter-integration.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Hardcore",
        game_mode="hardcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    now = datetime.now(UTC)

    for league, prices in (
        ("Hardcore", [10, 10, 10, 6]),
        ("Standard", [10, 10, 10, 4]),
    ):
        for index, price in enumerate(prices):
            store.add_observation(
                MarketObservation(
                    source="test feed",
                    league=league,
                    item_name="Expert Crossbow",
                    category=MarketCategory.RARE,
                    price_amount=price,
                    price_currency="Divine",
                    item_base="Expert Crossbow",
                    item_family="equipment",
                    mods=["Attack Speed"],
                    price_kind=PriceKind.LISTING,
                    observed_at=now - timedelta(hours=3 - index),
                )
            )
        store.add_mod_observation(
            ModComboObservation(
                source="test feed",
                league=league,
                item_base="Expert Crossbow",
                item_name="Expert Crossbow",
                item_family="equipment",
                mods=["Attack Speed"],
                price_amount=prices[-1],
                price_currency="Divine",
                divine_value=prices[-1],
                price_kind=PriceKind.LISTING,
                observed_at=now,
            )
        )

    scanner = client.get("/api/scanner/opportunities?min_deviation_pct=15")
    assert scanner.status_code == 200
    assert scanner.json()["league"] == "Hardcore"
    assert [row["league"] for row in scanner.json()["opportunities"]] == ["Hardcore"]
    assert scanner.json()["opportunities"][0]["current_price_divine"] == 6

    standard_scanner = client.get("/api/scanner/opportunities?min_deviation_pct=15&league=Standard")
    assert standard_scanner.status_code == 200
    assert standard_scanner.json()["league"] == "Standard"
    standard_leagues = [row["league"] for row in standard_scanner.json()["opportunities"]]
    assert standard_leagues == ["Standard"]
    assert standard_scanner.json()["opportunities"][0]["current_price_divine"] == 4

    valuations = client.get("/api/mods/valuations")
    assert valuations.status_code == 200
    assert [row["league"] for row in valuations.json()] == ["Hardcore"]
    assert valuations.json()[0]["median_divine"] == 6

    standard_valuations = client.get("/api/mods/valuations?league=Standard")
    assert standard_valuations.status_code == 200
    assert [row["league"] for row in standard_valuations.json()] == ["Standard"]
    assert standard_valuations.json()[0]["median_divine"] == 4


def test_worker_snapshot_triggers_price_alert_and_scanner_opportunity_end_to_end(
    tmp_path, monkeypatch
):
    store = MarketStore(tmp_path / "scanner-alert-flow.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    created_alert = client.post(
        "/api/alerts",
        json={
            "item_query": "Expert Crossbow",
            "league": "Standard",
            "target_divine": 8,
            "max_age_hours": 24,
            "price_kind": "listing",
        },
    )
    assert created_alert.status_code == 201
    alert_id = created_alert.json()["id"]

    now = datetime.now(UTC)
    item_name = "Expert Crossbow of Ruin"

    class SnapshotClient:
        def collect(self, league):
            observations = [
                MarketObservation(
                    source="poe.ninja economy API",
                    league=league,
                    item_name=item_name,
                    category=MarketCategory.RARE,
                    price_amount=price,
                    price_currency="Divine",
                    price_kind=kind,
                    observed_at=now - timedelta(hours=age),
                )
                for age, price, kind in (
                    (3, 10, PriceKind.LISTING),
                    (2, 11, PriceKind.LISTING),
                    (1, 9, PriceKind.LISTING),
                    (0, 6, PriceKind.LISTING),
                    (0, 1, PriceKind.ESTIMATE),
                )
            ]
            return observations, [], {"RareEquipment": 5}

    settings = Settings(
        data_dir=tmp_path,
        database_path=tmp_path / "scanner-alert-flow.db",
        league="Standard",
        refresh_seconds=3600,
        risk=RiskProfile(),
    )
    worker = MarketBackgroundWorker(store, settings, SnapshotClient)

    result = worker.run_once()

    assert result["market_observations_added"] == 5
    assert result["partial"] is False
    events_response = client.get("/api/alerts/events?unread_only=true")
    assert events_response.status_code == 200
    events = events_response.json()
    assert len(events) == 1
    assert events[0]["alert_id"] == alert_id
    assert events[0]["item_name"] == item_name
    assert events[0]["price_divine"] == 6
    assert events[0]["price_kind"] == "listing"

    scanner_response = client.get("/api/scanner/opportunities?min_deviation_pct=15")
    assert scanner_response.status_code == 200
    opportunity = next(
        row for row in scanner_response.json()["opportunities"] if row["item_name"] == item_name
    )
    assert opportunity["current_price_divine"] == 6
    assert opportunity["historical_median_divine"] == 10
    assert opportunity["deviation_pct"] == -40



def test_portfolio_risk_fx_and_league_settings_flow_across_workspaces(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "portfolio-risk-fx-workspaces.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)

    # The real stash seeds the isolated paper wallet; the paper ledger never
    # mutates the saved player profile.
    profile = client.put(
        "/api/profile",
        json={"divine_orbs": 100, "exalted_orbs": 0, "chaos_orbs": 1000},
    )
    assert profile.status_code == 200
    assert client.post("/api/paper/initialize").status_code == 200

    now = datetime.now(UTC)
    store.add_observation(
        MarketObservation(
            source="Standard completed-trade FX",
            league="Standard",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.001,
            price_currency="Divine",
            divine_value=0.001,
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=now,
        )
    )
    bought = client.post(
        "/api/paper/trades",
        json={
            "action": "buy",
            "item_name": "Cross-workspace Unique",
            "quantity": 1,
            "unit_price": 100,
            "price_currency": "Chaos",
        },
    )
    assert bought.status_code == 201
    assert bought.json()["trade"]["total_divine"] == 0.1
    assert bought.json()["portfolio"]["wallet"]["chaos_balance"] == 900

    # A fresh quote in the selected league marks the paper position. The
    # manual estimate is intentionally ignored by the portfolio.
    store.add_observation(
        MarketObservation(
            source="Standard completed-trade item quote",
            league="Standard",
            item_name="Cross-workspace Unique",
            category=MarketCategory.UNIQUE,
            price_amount=0.2,
            price_currency="Divine",
            divine_value=0.2,
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=now,
        )
    )
    store.add_observation(
        MarketObservation(
            source="Manual estimate",
            league="Standard",
            item_name="Cross-workspace Unique",
            category=MarketCategory.UNIQUE,
            price_amount=99,
            price_currency="Divine",
            divine_value=99,
            price_kind=PriceKind.ESTIMATE,
            observed_at=now,
        )
    )

    risk = client.put(
        "/api/paper/risk-settings",
        json={
            "preset": "custom",
            "reserve_mode": "amount",
            "reserve_value": 1000,
            "max_position_divine": 0.05,
            "max_invested_divine": 0.05,
            "max_loss_per_position_divine": 0.02,
            "max_open_positions": 1,
        },
    )
    assert risk.status_code == 200

    standard = client.get("/api/paper").json()
    assert standard["rates"]["chaos"] == 0.001
    assert standard["fx_rate_evidence"]["chaos"]["source"] == (
        "Standard completed-trade FX"
    )
    assert standard["positions"][0]["market_price_divine"] == 0.2
    assert standard["positions"][0]["market_price_kind"] == "completed_trade"
    assert standard["positions"][0]["unrealized_pnl_divine"] == 0.1
    assert standard["summary"]["cash_divine"] == 100.9
    assert standard["summary"]["deployed_divine"] == 0.1
    assert any(
        "invested-capital limit" in warning for warning in standard["risk_warnings"]
    )
    assert any(
        "per-position limit" in warning for warning in standard["risk_warnings"]
    )
    assert any("protected reserve" in warning for warning in standard["risk_warnings"])

    # Changing the app's active league must invalidate both the old FX rate
    # and the old item mark; neither Standard quote may leak into Hardcore.
    switched = client.put(
        "/api/settings",
        json={
            "league_selection": "Hardcore",
            "game_mode": "hardcore",
            "hotkey": "CTRL+SHIFT+D",
            "notifications_enabled": True,
            "sound_enabled": True,
            "experience_mode": "guided",
            "league_start_guide_enabled": True,
        },
    )
    assert switched.status_code == 200
    assert switched.json()["active_league"] == "Hardcore"

    hardcore = client.get("/api/paper").json()
    assert hardcore["rates"] == {"divine": 1.0}
    assert hardcore["summary"]["cash_divine"] is None
    assert hardcore["positions"][0]["market_price_divine"] is None
    assert hardcore["positions"][0]["unrealized_pnl_divine"] is None
    assert hardcore["summary"]["unrealized_pnl_divine"] is None

    # The paper ledger is persistent and separate from the real stash.
    assert hardcore["wallet"]["chaos_balance"] == 900
    assert hardcore["positions"][0]["item_name"] == "Cross-workspace Unique"
    assert client.get("/api/profile").json()["chaos_orbs"] == 1000
