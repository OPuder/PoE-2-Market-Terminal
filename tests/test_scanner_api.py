from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_scanner_api_returns_historical_price_deviation(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-api.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    start = datetime(2026, 12, 31, tzinfo=UTC)
    for hour, price in enumerate([10, 11, 9, 6]):
        store.add_observation(
            MarketObservation(
                source="test-feed",
                league="Standard",
                item_name="Example Unique",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                observed_at=start + timedelta(hours=hour),
            )
        )

    response = client.get("/api/scanner/opportunities?min_deviation_pct=15")

    assert response.status_code == 200
    result = response.json()
    assert result["count"] == 1
    assert result["opportunities"][0]["signal"] == "below_baseline"
    assert result["opportunities"][0]["deviation_pct"] == -40
    assert result["opportunities"][0]["current_price_amount"] == 6
    assert result["opportunities"][0]["price_currency"] == "Divine"
    assert "not measurable" in result["arbitrage_status"].lower()


def test_scanner_api_rejects_invalid_threshold(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-invalid.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )

    response = TestClient(main.app).get("/api/scanner/opportunities?min_deviation_pct=120")

    assert response.status_code == 422


def test_scanner_api_enriches_exact_mod_combo_without_mixing_price_kinds_or_leagues(
    tmp_path, monkeypatch
):
    from poe2_market_terminal.market import PriceKind
    from poe2_market_terminal.mod_valuation import ModComboObservation

    store = MarketStore(tmp_path / "scanner-mod-context.db")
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
    for index, price in enumerate([10, 11, 9, 6]):
        store.add_observation(
            MarketObservation(
                source="verified-listing",
                league="Standard",
                item_name="Expert Bow",
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base="Expert Bow",
                item_family="equipment",
                mods=["Attack Speed"],
                observed_at=now - timedelta(hours=3 - index),
            )
        )

    for league, kind, price in (
        ("Standard", PriceKind.LISTING, 6),
        ("Standard", PriceKind.COMPLETED_TRADE, 5),
        ("Standard", PriceKind.ESTIMATE, 999),
        ("Hardcore", PriceKind.LISTING, 100),
    ):
        store.add_mod_observation(
            ModComboObservation(
                source=(
                    "verified-listing"
                    if league == "Standard" and kind == PriceKind.LISTING
                    else f"{league}-{kind.value}"
                ),
                league=league,
                item_base="Expert Bow",
                item_family="equipment",
                mods=["Attack Speed"],
                price_amount=price,
                price_currency="Divine",
                price_kind=kind,
                observed_at=now,
            )
        )

    store.add_mod_observation(
        ModComboObservation(
            source="unrelated source",
            league="Standard",
            item_base="Expert Bow",
            item_family="equipment",
            mods=["Attack Speed"],
            price_amount=999,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
            observed_at=now,
        )
    )

    response = client.get("/api/scanner/opportunities?league=Standard&min_deviation_pct=15")

    assert response.status_code == 200
    opportunities = response.json()["opportunities"]
    assert len(opportunities) == 1
    opportunity = opportunities[0]
    assert opportunity["price_kind"] == "listing"
    assert opportunity["current_price_amount"] == 6
    assert opportunity["price_currency"] == "Divine"
    context = opportunity["mod_market_context"]
    assert context["sample_count"] == 1
    assert context["median_divine"] == 6
    assert context["price_kind"] == "listing"
    assert context["source"] == "verified-listing"
    assert "not a guaranteed sale price" in context["interpretation"]


def test_scanner_api_does_not_merge_manual_and_feed_history(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-source-isolation.db")
    monkeypatch.setattr(main, "store", store)
    now = datetime.now(UTC)
    for hour in range(3):
        store.add_observation(
            MarketObservation(
                source="poe.ninja economy API",
                league="Standard",
                item_name="Same Unique",
                category=MarketCategory.UNIQUE,
                price_amount=10,
                price_currency="Divine",
                observed_at=now - timedelta(hours=3 - hour),
            )
        )
    store.add_observation(
        MarketObservation(
            source="manual listing",
            league="Standard",
            item_name="Same Unique",
            category=MarketCategory.UNIQUE,
            price_amount=6,
            price_currency="Divine",
            observed_at=now,
        )
    )

    response = TestClient(main.app).get("/api/scanner/opportunities?league=%20Standard%20")

    assert response.status_code == 200
    assert response.json()["opportunities"] == []



def test_scanner_api_rejects_invalid_maximum_age(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-invalid-age.db")
    monkeypatch.setattr(main, "store", store)
    response = TestClient(main.app).get("/api/scanner/opportunities?max_age_hours=0")
    assert response.status_code == 422
