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
