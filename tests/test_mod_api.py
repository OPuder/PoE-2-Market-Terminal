from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.storage import MarketStore


def test_regex_endpoint_builds_search_for_all_mods():
    response = TestClient(main.app).post(
        "/api/mods/regex",
        json={
            "item_base": "Expert Bow",
            "mods": ["increased Attack Speed", "+2 to Projectile Skills"],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["pattern"] == (
        '"Expert Bow" "increased Attack Speed" "\\+2 to Projectile Skills"'
    )
    assert payload["fits"] is True


def test_mod_observation_endpoint_persists_item_combo(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "test.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    response = client.post(
        "/api/mods/observations",
        json={
            "source": "test listing",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed", "Projectile Skills"],
            "price_amount": 8,
            "price_currency": "Divine",
        },
    )

    assert response.status_code == 201
    assert response.json()["normalized_divine"] == 8
    assert store.mod_observation_count() == 1
