from fastapi.testclient import TestClient

from poe2_market_terminal.ingame_companion import build_price_check_url
from poe2_market_terminal.item_import import ItemTextRequest, parse_item_text
from poe2_market_terminal.main import app
from poe2_market_terminal.price_check import (
    PriceCheckRequest,
    PriceListingRequest,
    listing_observation,
    prepare_price_check,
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
