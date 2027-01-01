import pytest
from pydantic import ValidationError

from poe2_market_terminal.farm_research import (
    FarmRunEconomicsRequest,
    calculate_farm_run_economics,
)


def make_request(**overrides):
    values = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 10,
        "duration_minutes": 120,
        "entry_cost_per_run_divine": 0.2,
        "additional_cost_total_divine": 0.5,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.01,
                "value_basis": "completed_trade",
            },
            {
                "name": "Catalyst",
                "quantity": 20,
                "unit_value_divine": 0.02,
                "value_basis": "manual_estimate",
            },
        ],
    }
    values.update(overrides)
    return FarmRunEconomicsRequest(**values)


def test_farm_sample_calculates_cost_revenue_net_roi_and_hourly_result():
    result = calculate_farm_run_economics(make_request())
    assert result["total_cost_divine"] == pytest.approx(2.5)
    assert result["known_reward_value_divine"] == pytest.approx(1.4)
    assert result["net_result_divine"] == pytest.approx(-1.1)
    assert result["net_per_run_divine"] == pytest.approx(-0.11)
    assert result["net_per_hour_divine"] == pytest.approx(-0.55)
    assert result["roi_pct"] == pytest.approx(-44)
    assert result["reward_rows"][0]["value_basis"] == "completed_trade"
    assert result["automatic_farming_or_trading"] is False


def test_farm_sample_withholds_net_when_any_nonzero_reward_is_unpriced():
    result = calculate_farm_run_economics(
        make_request(
            rewards=[
                {
                    "name": "Known",
                    "quantity": 10,
                    "unit_value_divine": 0.1,
                    "value_basis": "listing",
                },
                {
                    "name": "Unknown drop",
                    "quantity": 1,
                    "unit_value_divine": None,
                    "value_basis": "unknown",
                },
            ]
        )
    )
    assert result["known_reward_value_divine"] == pytest.approx(1)
    assert result["total_reward_value_divine"] is None
    assert result["net_result_divine"] is None
    assert result["roi_pct"] is None
    assert result["unpriced_rewards"] == ["Unknown drop"]


def test_zero_quantity_unpriced_reward_does_not_block_sample_result():
    result = calculate_farm_run_economics(
        make_request(
            rewards=[
                {
                    "name": "Not dropped",
                    "quantity": 0,
                    "unit_value_divine": None,
                    "value_basis": "unknown",
                },
                {
                    "name": "Currency",
                    "quantity": 10,
                    "unit_value_divine": 0.1,
                    "value_basis": "completed_trade",
                },
            ]
        )
    )
    assert result["net_result_divine"] is not None
    assert result["unpriced_rewards"] == []


def test_farm_sample_requires_unique_reward_names_and_positive_run_count():
    with pytest.raises(ValidationError, match="unique"):
        make_request(
            rewards=[
                {"name": "same", "quantity": 1, "unit_value_divine": 1},
                {"name": "SAME", "quantity": 2, "unit_value_divine": 2},
            ]
        )
    with pytest.raises(ValidationError):
        make_request(runs_completed=0)


def test_farm_sample_api_returns_explicitly_measured_result():
    from fastapi.testclient import TestClient

    from poe2_market_terminal.main import app

    response = TestClient(app).post(
        "/api/farm-research/calculate", json=make_request().model_dump()
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["sample_basis"] == "observed_sample"
    assert "No drop rates" in payload["limitations"][1]


def test_farm_history_summary_interval_requires_five_priced_batches():
    from poe2_market_terminal.farm_research import summarize_farm_research_history

    samples = [
        {
            "request": {"activity_name": "Breach", "league": "Current", "runs_completed": 10},
            "result": {"valuation_complete": True, "net_per_run_divine": value},
        }
        for value in (-0.2, 0.1, 0.0, 0.3, 0.2)
    ]
    samples.append(
        {
            "request": {"activity_name": "Breach", "league": "Current", "runs_completed": 5},
            "result": {"valuation_complete": False, "net_per_run_divine": None},
        }
    )

    result = summarize_farm_research_history(samples)
    assert len(result) == 1
    group = result[0]
    assert group["sample_count"] == 6
    assert group["priced_sample_count"] == 5
    assert group["unpriced_sample_count"] == 1
    assert group["total_runs_recorded"] == 55
    assert group["priced_runs"] == 50
    assert group["mean_net_per_run_divine"] == pytest.approx(0.08)
    assert group["median_net_per_run_divine"] == pytest.approx(0.1)
    assert group["min_net_per_run_divine"] == pytest.approx(-0.2)
    assert group["max_net_per_run_divine"] == pytest.approx(0.3)
    interval = group["confidence_interval_95"]
    assert interval["lower"] < 0.08 < interval["upper"]
    assert interval["confidence_level"] == 0.95
    assert "saved batch means" in interval["method"]
    assert "not a forecast" in group["interpretation"]


def test_farm_history_summary_separates_activity_and_league_and_withholds_small_sample_interval():
    from poe2_market_terminal.farm_research import summarize_farm_research_history

    samples = [
        {
            "request": {"activity_name": "Breach", "league": "Current", "runs_completed": 1},
            "result": {"valuation_complete": True, "net_per_run_divine": 0.5},
        },
        {
            "request": {"activity_name": "Breach", "league": "Standard", "runs_completed": 1},
            "result": {"valuation_complete": True, "net_per_run_divine": 0.9},
        },
        {
            "request": {"activity_name": "Expedition", "league": "Current", "runs_completed": 1},
            "result": {"valuation_complete": True, "net_per_run_divine": 0.2},
        },
        {
            "request": {"activity_name": "Breach", "league": "Current", "runs_completed": 1},
            "result": {"valuation_complete": True, "net_per_run_divine": float("nan")},
        },
    ]

    result = summarize_farm_research_history(samples)
    assert [(row["activity_name"], row["league"]) for row in result] == [
        ("Breach", "Current"),
        ("Breach", "Standard"),
        ("Expedition", "Current"),
    ]
    assert result[0]["priced_sample_count"] == 1
    assert result[0]["confidence_interval_95"] is None
    assert result[0]["status"] == "insufficient_samples"


def test_farm_history_summary_rejects_invalid_minimum_sample_setting():
    from poe2_market_terminal.farm_research import summarize_farm_research_history

    with pytest.raises(ValueError, match="at least 2"):
        summarize_farm_research_history([], minimum_samples=1)


def test_farm_history_summary_separates_reward_price_bases():
    from poe2_market_terminal.farm_research import summarize_farm_research_history

    samples = []
    for basis, value in (("completed_trade", 0.2), ("listing", 0.8), ("manual_estimate", 0.5)):
        for _ in range(5):
            samples.append(
                {
                    "request": {
                        "activity_name": "Breach",
                        "league": "Current",
                        "runs_completed": 10,
                    },
                    "result": {
                        "valuation_complete": True,
                        "net_per_run_divine": value,
                        "reward_rows": [
                            {
                                "name": "Splinter",
                                "quantity": 10,
                                "value_basis": basis,
                            }
                        ],
                    },
                }
            )

    result = summarize_farm_research_history(samples)
    assert len(result) == 3
    assert [row["valuation_basis"] for row in result] == [
        "Splinter: completed_trade",
        "Splinter: listing",
        "Splinter: manual_estimate",
    ]
    assert all(row["priced_sample_count"] == 5 for row in result)
    assert [row["mean_net_per_run_divine"] for row in result] == [0.2, 0.8, 0.5]
