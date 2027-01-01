from fastapi.testclient import TestClient

from poe2_market_terminal.ingame_companion import build_price_check_url
from poe2_market_terminal.item_import import ItemTextRequest, parse_item_text
from poe2_market_terminal.main import app
from poe2_market_terminal.price_check import (
    PriceCheckRequest,
    PriceListingRequest,
    evaluate_listing,
    listing_observation,
    prepare_price_check,
    PriceSniperRequest,
)

ITEM_TEXT = """Rarity: Rare
Doom Grip
Expert Ring
--------
Item Level: 82
--------
+120 to maximum Life
+35% to Fire Resistance
+28% to Lightning Resistance
"""


def test_prepare_price_check_parses_item_and_trade_destination():
    result = prepare_price_check(PriceCheckRequest(item_text=ITEM_TEXT, league="Dawn of the Hunt"))

    assert result["item_name"] == "Doom Grip"
    assert result["item_base"] == "Expert Ring"
    assert "+120 to maximum Life" in result["mods"]
    assert result["trade_url"].endswith("Dawn%20of%20the%20Hunt")
    assert result["price_kind"] == "listing"
    assert result["automatic_trade_execution"] is False


def test_listing_observation_keeps_listing_provenance():
    observation = listing_observation(
        PriceListingRequest(
            item_name="Doom Grip",
            item_base="Expert Ring",
            league="Test League",
            price_amount=3.5,
            price_currency="Divine",
            source_id="manual-check-1",
        )
    )

    assert observation.source == "Exiled-style ingame price check (user verified)"
    assert observation.price_kind.value == "listing"
    assert observation.category.value == "rare"
    assert observation.normalized_divine() == 3.5


def test_hotkey_url_encodes_copied_item_text():
    url = build_price_check_url(ITEM_TEXT)

    assert url.startswith("http://127.0.0.1:8765/?price_check=")
    assert "Rarity%3A%20Rare" in url


def test_hotkey_url_rejects_empty_and_oversized_clipboard():
    import pytest

    with pytest.raises(ValueError):
        build_price_check_url("  ")
    with pytest.raises(ValueError):
        build_price_check_url("x" * 20_001)


def test_price_check_api_prepares_and_stores_observation(tmp_path, monkeypatch):
    from poe2_market_terminal import main
    from poe2_market_terminal.storage import MarketStore

    store = MarketStore(tmp_path / "price-check.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(app)

    prepared = client.post(
        "/api/price-check/prepare",
        json={"item_text": ITEM_TEXT, "league": "Test League"},
    )
    assert prepared.status_code == 200
    assert prepared.json()["item_base"] == "Expert Ring"

    saved = client.post(
        "/api/price-check/observations",
        json={
            "item_name": "Doom Grip",
            "item_base": "Expert Ring",
            "league": "Test League",
            "price_amount": 3.5,
            "price_currency": "Divine",
        },
    )
    assert saved.status_code == 201
    assert saved.json()["observation"]["price_kind"] == "listing"
    assert len(store.recent_observations()) == 1


def test_parse_item_text_identifies_waystone_family_and_tier():
    result = parse_item_text(
        ItemTextRequest(
            item_text="""Rarity: Rare\nDread\nWaystone\nWaystone Tier: 15\nArea contains an additional Expedition\n"""
        )
    )
    assert result["item_family"] == "waystone"
    assert result["tier"] == 15



def test_price_sniper_compares_exact_fresh_history_and_separates_price_kinds():
    from datetime import UTC, datetime, timedelta

    from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind

    now = datetime.now(UTC)
    observations = []
    for index, price in enumerate((10, 11, 9)):
        observations.append(
            MarketObservation(
                source="historical-listing",
                league="Standard",
                item_name=f"Old Rare {index}",
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life", "+35 Fire Resistance"],
                price_kind=PriceKind.LISTING,
                observed_at=now - timedelta(hours=index + 1),
            )
        )
    for index, price in enumerate((8, 8.5, 9)):
        observations.append(
            MarketObservation(
                source="completed-trade",
                league="Standard",
                item_name=f"Sold Rare {index}",
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life", "+35 Fire Resistance"],
                price_kind=PriceKind.COMPLETED_TRADE,
                observed_at=now - timedelta(hours=index + 1),
            )
        )
    observations.extend(
        [
            MarketObservation(
                source="wrong-league",
                league="Hardcore",
                item_name="Wrong League",
                category=MarketCategory.RARE,
                price_amount=1,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life", "+35 Fire Resistance"],
                observed_at=now,
            ),
            MarketObservation(
                source="wrong-mods",
                league="Standard",
                item_name="Wrong Mods",
                category=MarketCategory.RARE,
                price_amount=1,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life"],
                observed_at=now,
            ),
            MarketObservation(
                source="stale",
                league="Standard",
                item_name="Stale",
                category=MarketCategory.RARE,
                price_amount=1,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life", "+35 Fire Resistance"],
                observed_at=now - timedelta(days=3),
            ),
            MarketObservation(
                source="different-currency",
                league="Standard",
                item_name="Chaos Quote",
                category=MarketCategory.RARE,
                price_amount=1,
                price_currency="Chaos",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["+120 Life", "+35 Fire Resistance"],
                observed_at=now,
            ),
        ]
    )
    request = PriceSniperRequest(
        item_name="New Rare",
        item_base="Expert Ring",
        league="Standard",
        price_amount=7,
        price_currency="Divine",
        mods=["+35 Fire Resistance", "+120 Life"],
        item_family="equipment",
    )

    result = evaluate_listing(request, observations)

    assert result["verdict"] == "potentially_underpriced"
    assert result["comparisons"]["listing"]["sample_count"] == 3
    assert result["comparisons"]["listing"]["median"] == 10
    assert result["comparisons"]["completed_trade"]["sample_count"] == 3
    assert result["comparisons"]["completed_trade"]["median"] == 8.5
    assert result["deviation_pct"]["listing"] == -30
    assert result["deviation_pct"]["completed_trade"] == -17.65
    assert result["automatic_trade_execution"] is False


def test_price_sniper_returns_insufficient_history_without_inventing_baseline():
    request = PriceSniperRequest(
        item_name="Doom Grip",
        item_base="Expert Ring",
        league="Standard",
        price_amount=2,
        price_currency="Divine",
    )
    result = evaluate_listing(request, [])

    assert result["verdict"] == "insufficient_history"
    assert result["comparisons"]["listing"] is None
    assert result["comparisons"]["completed_trade"] is None
    assert result["deviation_pct"]["listing"] is None


def test_price_sniper_api_uses_saved_observations(tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from poe2_market_terminal import main
    from poe2_market_terminal.market import MarketCategory, MarketObservation
    from poe2_market_terminal.storage import MarketStore

    store = MarketStore(tmp_path / "sniper-api.db")
    monkeypatch.setattr(main, "store", store)
    now = datetime.now(UTC)
    for index, price in enumerate((10, 11, 9)):
        store.add_observation(
            MarketObservation(
                source="verified",
                league="Standard",
                item_name=f"Ring {index}",
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base="Expert Ring",
                item_family="equipment",
                mods=["Life"],
                observed_at=now - timedelta(hours=index + 1),
            )
        )

    response = TestClient(main.app).post(
        "/api/price-check/evaluate",
        json={
            "item_name": "Current Ring",
            "item_base": "Expert Ring",
            "league": "Standard",
            "price_amount": 7,
            "price_currency": "Divine",
            "item_family": "equipment",
            "mods": ["Life"],
        },
    )

    assert response.status_code == 200
    assert response.json()["verdict"] == "potentially_underpriced"
    assert response.json()["comparisons"]["listing"]["sample_count"] == 3
