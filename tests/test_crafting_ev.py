import pytest
from pydantic import ValidationError

from poe2_market_terminal.crafting_ev import (
    CraftingEVRequest,
    calculate_crafting_ev,
)


def test_batch_crafting_ev_calculates_profit_loss_hits_and_break_even():
    request = CraftingEVRequest(
        item_family="waystone",
        item_base="Waystone",
        tier=15,
        target_mod_combo="Expedition + additional bosses",
        batch_size=10,
        base_cost_divine=1,
        crafting_cost_divine=1,
        target_profit_per_item_divine=1,
        probability_source="Manual assumption",
        outcomes=[
            {
                "label": "Low roll",
                "probability_pct": 70,
                "expected_sale_divine": 0.5,
                "is_valuable_hit": False,
            },
            {
                "label": "Average roll",
                "probability_pct": 25,
                "expected_sale_divine": 2,
                "is_valuable_hit": False,
            },
            {
                "label": "Valuable hit",
                "probability_pct": 5,
                "expected_sale_divine": 20,
                "is_valuable_hit": True,
            },
        ],
    )

    result = calculate_crafting_ev(request)

    assert result["unit_cost_divine"] == 2
    assert result["batch_cost_divine"] == 20
    assert result["expected_sale_per_item_divine"] == pytest.approx(1.85)
    assert result["expected_net_profit_per_item_divine"] == pytest.approx(-0.15)
    assert result["expected_net_profit_batch_divine"] == pytest.approx(-1.5)
    assert result["probability_of_loss_pct"] == 70
    assert result["probability_of_target_profit_pct"] == 5
    assert result["valuable_hit_probability_pct"] == 5
    assert result["expected_valuable_hits"] == pytest.approx(0.5)
    assert result["break_even_hit_probability_pct"] == pytest.approx(5.786, abs=0.001)
    assert result["automatic_trading"] is False
    assert "user-supplied assumptions" in result["data_basis"]


def test_crafting_ev_rejects_probability_distribution_not_equal_to_100():
    with pytest.raises(ValidationError, match="add up to 100"):
        CraftingEVRequest(
            item_family="tablet",
            item_base="Precursor Tablet",
            tier=5,
            batch_size=5,
            base_cost_divine=1,
            crafting_cost_divine=0.1,
            outcomes=[
                {"label": "Low", "probability_pct": 80, "expected_sale_divine": 0.5},
                {"label": "High", "probability_pct": 10, "expected_sale_divine": 10},
            ],
        )


def test_crafting_ev_does_not_invent_break_even_hit_rate_without_hit_group():
    request = CraftingEVRequest(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=5,
        batch_size=1,
        base_cost_divine=1,
        crafting_cost_divine=0,
        outcomes=[
            {"label": "A", "probability_pct": 50, "expected_sale_divine": 1},
            {"label": "B", "probability_pct": 50, "expected_sale_divine": 2},
        ],
    )

    result = calculate_crafting_ev(request)

    assert result["break_even_hit_probability_pct"] is None


def test_crafting_ev_api_returns_user_assumption_results():
    from fastapi.testclient import TestClient

    from poe2_market_terminal.main import app

    response = TestClient(app).post(
        "/api/crafting/ev",
        json={
            "item_family": "tablet",
            "item_base": "Precursor Tablet",
            "tier": 5,
            "batch_size": 5,
            "base_cost_divine": 0.5,
            "crafting_cost_divine": 0.2,
            "probability_source": "Manual test assumption",
            "outcomes": [
                {"label": "Low", "probability_pct": 80, "expected_sale_divine": 0.3},
                {
                    "label": "Valuable",
                    "probability_pct": 20,
                    "expected_sale_divine": 2,
                    "is_valuable_hit": True,
                },
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["batch_size"] == 5
    assert response.json()["probability_source"] == "Manual test assumption"
    assert response.json()["automatic_trading"] is False
    assert response.json()["market_context"]["status"] == "not_requested"


def test_crafting_recipes_can_be_saved_loaded_updated_and_deleted(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from poe2_market_terminal import main
    from poe2_market_terminal.storage import MarketStore

    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "crafting-recipes.db"))
    client = TestClient(main.app)
    recipe_request = {
        "item_family": "waystone",
        "item_base": "Waystone",
        "tier": 15,
        "batch_size": 20,
        "base_cost_divine": 0.1,
        "crafting_cost_divine": 0.2,
        "probability_source": "Manual assumption",
        "outcomes": [
            {"label": "Low", "probability_pct": 90, "expected_sale_divine": 0.1},
            {
                "label": "Hit",
                "probability_pct": 10,
                "expected_sale_divine": 5,
                "is_valuable_hit": True,
            },
        ],
    }

    saved = client.post(
        "/api/crafting/recipes",
        json={"name": "Waystone T15", "request": recipe_request},
    )
    assert saved.status_code == 200
    recipe_id = saved.json()["id"]

    loaded = client.get("/api/crafting/recipes").json()
    assert len(loaded) == 1
    assert loaded[0]["request"]["tier"] == 15

    recipe_request["batch_size"] = 30
    updated = client.post(
        "/api/crafting/recipes",
        json={"name": "waystone t15", "request": recipe_request},
    )
    assert updated.status_code == 200
    assert updated.json()["id"] == recipe_id
    assert len(client.get("/api/crafting/recipes").json()) == 1
    assert client.get("/api/crafting/recipes").json()[0]["request"]["batch_size"] == 30

    deleted = client.delete(f"/api/crafting/recipes/{recipe_id}")
    assert deleted.status_code == 200
    assert client.get("/api/crafting/recipes").json() == []


def test_crafting_ev_market_context_is_exact_fresh_league_and_price_kind_scoped(
    tmp_path, monkeypatch
):
    from datetime import UTC, datetime, timedelta

    from fastapi.testclient import TestClient

    from poe2_market_terminal import main
    from poe2_market_terminal.market import PriceKind
    from poe2_market_terminal.mod_valuation import ModComboObservation
    from poe2_market_terminal.storage import MarketStore

    store = MarketStore(tmp_path / "crafting-market-context.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    now = datetime.now(UTC)
    observations = [
        ("base listing", "Standard", [], PriceKind.LISTING, 4, now),
        ("target listing", "Standard", ["Attack Speed"], PriceKind.LISTING, 12, now),
        ("base completed", "Standard", [], PriceKind.COMPLETED_TRADE, 4, now),
        ("target completed", "Standard", ["Attack Speed"], PriceKind.COMPLETED_TRADE, 10, now),
        ("estimate", "Standard", ["Attack Speed"], PriceKind.ESTIMATE, 999, now),
        ("other league", "Hardcore", ["Attack Speed"], PriceKind.LISTING, 500, now),
        (
            "stale listing",
            "Standard",
            ["Attack Speed"],
            PriceKind.LISTING,
            400,
            now - timedelta(days=3),
        ),
        ("other tier", "Standard", ["Attack Speed"], PriceKind.LISTING, 300, now),
    ]
    for source, league, mods, kind, price, observed_at in observations:
        store.add_mod_observation(
            ModComboObservation(
                source=source,
                league=league,
                item_base="Precursor Tablet",
                item_family="tablet",
                tier=5 if source != "other tier" else 6,
                mods=mods,
                price_amount=price,
                price_currency="Divine",
                price_kind=kind,
                observed_at=observed_at,
            )
        )

    response = TestClient(main.app).post(
        "/api/crafting/ev",
        json={
            "item_family": "tablet",
            "item_base": "Precursor Tablet",
            "tier": 5,
            "target_mods": ["Attack Speed"],
            "target_mod_combo": "Attack Speed",
            "batch_size": 5,
            "base_cost_divine": 0.5,
            "crafting_cost_divine": 0.2,
            "probability_source": "Manual test assumption",
            "outcomes": [
                {"label": "Low", "probability_pct": 80, "expected_sale_divine": 0.3},
                {
                    "label": "Valuable",
                    "probability_pct": 20,
                    "expected_sale_divine": 2,
                    "is_valuable_hit": True,
                },
            ],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    context = payload["market_context"]
    assert context["status"] == "matched"
    assert context["league"] == "Standard"
    assert context["probabilities_from_market"] is False
    assert context["expected_sale_prices_from_market"] is False
    assert payload["probability_source"] == "Manual test assumption"
    assert payload["expected_sale_per_item_divine"] == 0.64
    rows = {row["price_kind"]: row for row in context["price_observations"]}
    assert set(rows) == {"listing", "completed_trade"}
    assert rows["listing"]["median_divine"] == 12
    assert rows["listing"]["premium_vs_base_divine"] == 8
    assert rows["listing"]["sample_count"] == 1
    assert rows["completed_trade"]["median_divine"] == 10
    assert rows["completed_trade"]["premium_vs_base_divine"] == 6


def test_crafting_ev_supports_the_full_ten_outcome_model():
    outcomes = [
        {
            "label": f"Outcome {index + 1}",
            "probability_pct": 10,
            "expected_sale_divine": float(index + 1),
            "is_valuable_hit": index >= 7,
        }
        for index in range(10)
    ]
    request = CraftingEVRequest(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=5,
        batch_size=20,
        base_cost_divine=0.5,
        crafting_cost_divine=0.1,
        outcomes=outcomes,
    )

    result = calculate_crafting_ev(request)

    assert len(result["outcomes"]) == 10
    assert result["expected_sale_per_item_divine"] == pytest.approx(5.5)
    assert result["valuable_hit_probability_pct"] == 30
    assert result["expected_valuable_hits"] == 6
