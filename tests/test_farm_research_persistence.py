from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.storage import MarketStore


def test_farm_research_history_api_create_edit_delete_and_validation(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "farm.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    payload = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 10,
        "duration_minutes": 60,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.02,
                "value_basis": "completed_trade",
            }
        ],
    }

    created = client.post("/api/farm-research/runs", json=payload)
    assert created.status_code == 201
    run_id = created.json()["id"]
    assert created.json()["result"]["net_result_divine"] == 1.0

    listed = client.get("/api/farm-research/runs")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    changed = {**payload, "runs_completed": 20}
    updated = client.put(f"/api/farm-research/runs/{run_id}", json=changed)
    assert updated.status_code == 200
    assert updated.json()["request"]["runs_completed"] == 20
    assert updated.json()["result"]["total_cost_divine"] == 2.0

    missing = client.put("/api/farm-research/runs/99999", json=payload)
    assert missing.status_code == 404

    deleted = client.delete(f"/api/farm-research/runs/{run_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.delete(f"/api/farm-research/runs/{run_id}").status_code == 404

    invalid = client.post("/api/farm-research/runs", json={**payload, "runs_completed": 0})
    assert invalid.status_code == 422


def test_farm_research_summary_api_aggregates_persisted_samples_by_activity_and_league(
    tmp_path,
    monkeypatch,
):
    store = MarketStore(tmp_path / "farm-summary.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    payload = {
        "activity_name": "Breachstone",
        "league": "Current",
        "runs_completed": 10,
        "duration_minutes": 60,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.02,
                "value_basis": "completed_trade",
            }
        ],
    }
    for _ in range(5):
        response = client.post("/api/farm-research/runs", json=payload)
        assert response.status_code == 201

    summary = client.get("/api/farm-research/summary")
    assert summary.status_code == 200
    groups = summary.json()
    assert len(groups) == 1
    assert groups[0]["activity_name"] == "Breachstone"
    assert groups[0]["league"] == "Current"
    assert groups[0]["sample_count"] == 5
    assert groups[0]["priced_sample_count"] == 5
    assert groups[0]["confidence_interval_95"]["confidence_level"] == 0.95
    assert "not a forecast" in groups[0]["interpretation"]


def test_farm_research_summary_api_validates_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "farm-summary-limit.db"))
    response = TestClient(main.app).get("/api/farm-research/summary?limit=501")
    assert response.status_code == 422


def test_farm_research_summary_api_keeps_price_bases_separate(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "farm-price-basis.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    base_payload = {
        "activity_name": "Breachstone",
        "league": "Current",
        "runs_completed": 10,
        "duration_minutes": 60,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.02,
                "value_basis": "completed_trade",
            }
        ],
    }
    for basis, unit_value in (("completed_trade", 0.02), ("listing", 0.04)):
        payload = {
            **base_payload,
            "rewards": [
                {
                    **base_payload["rewards"][0],
                    "value_basis": basis,
                    "unit_value_divine": unit_value,
                }
            ],
        }
        for _ in range(5):
            assert client.post("/api/farm-research/runs", json=payload).status_code == 201

    response = client.get("/api/farm-research/summary")
    assert response.status_code == 200
    groups = response.json()
    assert len(groups) == 2
    assert [group["valuation_basis"] for group in groups] == [
        "Splinter: completed_trade",
        "Splinter: listing",
    ]
    assert all(group["priced_sample_count"] == 5 for group in groups)
