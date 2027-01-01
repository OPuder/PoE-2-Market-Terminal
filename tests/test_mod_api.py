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


def test_mod_observations_flow_into_league_scoped_combo_valuation_api(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "mod-valuation-integration.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    observations = [
        {
            "source": "mod listing",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": [],
            "price_amount": 4,
            "price_currency": "Divine",
        },
        {
            "source": "mod listing",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed"],
            "price_amount": 12,
            "price_currency": "Divine",
            "price_kind": "listing",
        },
        {
            "source": "completed sale",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed"],
            "price_amount": 10,
            "price_currency": "Divine",
            "price_kind": "completed_trade",
        },
        {
            "source": "other league",
            "league": "Hardcore",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed"],
            "price_amount": 30,
            "price_currency": "Divine",
        },
    ]
    for observation in observations:
        response = client.post("/api/mods/observations", json=observation)
        assert response.status_code == 201

    response = client.get("/api/mods/valuations?league=Standard")

    assert response.status_code == 200
    valuations = response.json()
    combo_rows = [row for row in valuations if row["mods"] == ["Attack Speed"]]
    assert len(combo_rows) == 2
    by_kind = {row["price_kind"]: row for row in combo_rows}
    assert by_kind["listing"]["median_divine"] == 12
    assert by_kind["listing"]["premium_vs_base_divine"] == 8
    assert by_kind["completed_trade"]["median_divine"] == 10
    assert all(row["sample_count"] == 1 for row in combo_rows)



def test_mod_valuation_api_keeps_exact_combo_statistics_separate_by_source(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "mod-source-isolation.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    observations = [
        {
            "source": "poe.ninja",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": [],
            "price_amount": 4,
            "price_currency": "Divine",
        },
        {
            "source": "poe.ninja",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed"],
            "price_amount": 12,
            "price_currency": "Divine",
        },
        {
            "source": "manual verified",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": [],
            "price_amount": 20,
            "price_currency": "Divine",
        },
        {
            "source": "manual verified",
            "league": "Standard",
            "item_base": "Expert Bow",
            "mods": ["Attack Speed"],
            "price_amount": 22,
            "price_currency": "Divine",
        },
    ]
    for observation in observations:
        assert client.post("/api/mods/observations", json=observation).status_code == 201

    response = client.get("/api/mods/valuations?league=Standard")

    assert response.status_code == 200
    combos = [row for row in response.json() if row["mods"] == ["Attack Speed"]]
    assert len(combos) == 2
    by_source = {row["latest_source"]: row for row in combos}
    assert by_source["poe.ninja"]["premium_vs_base_divine"] == 8
    assert by_source["manual verified"]["premium_vs_base_divine"] == 2
