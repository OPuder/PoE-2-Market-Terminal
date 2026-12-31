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
