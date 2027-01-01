from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.storage import MarketStore


def test_research_queue_deduplicates_exact_combo_and_preserves_tier(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "research-queue.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    payload = {
        "item_family": "waystone",
        "item_base": "Waystone",
        "tier": 15,
        "mods": ["Expedition", "Additional Bosses"],
        "league": "Standard",
        "priority": 50,
        "reason": "mod_combo_review",
    }

    first = client.post("/api/research-queue", json=payload)
    assert first.status_code == 200
    task_id = first.json()["id"]

    updated_payload = {**payload, "mods": ["additional bosses", "expedition"], "priority": 80}
    second = client.post("/api/research-queue", json=updated_payload)
    assert second.status_code == 200
    assert second.json()["id"] == task_id
    assert second.json()["priority"] == 80
    assert len(client.get("/api/research-queue").json()) == 1

    marked = client.patch(
        f"/api/research-queue/{task_id}",
        json={"status": "ready_for_review"},
    )
    assert marked.status_code == 200
    assert marked.json()["status"] == "ready_for_review"
    assert marked.json()["tier"] == 15

    deleted = client.delete(f"/api/research-queue/{task_id}")
    assert deleted.status_code == 200
    assert client.get("/api/research-queue").json() == []


def test_research_queue_keeps_tablet_and_waystone_tiers_separate(tmp_path):
    store = MarketStore(tmp_path / "research-tier.db")
    common = {
        "item_family": "waystone",
        "item_base": "Waystone",
        "mods": ["Expedition"],
        "league": "Standard",
    }
    store.add_research_task(**common, tier=10)
    store.add_research_task(**common, tier=15)

    tasks = store.list_research_tasks()

    assert len(tasks) == 2
    assert {task["tier"] for task in tasks} == {10, 15}



def test_research_queue_survives_database_reopen_with_status_and_notes(tmp_path):
    database = tmp_path / "research-restart.db"
    store = MarketStore(database)
    task = store.add_research_task(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=15,
        mods=["Area contains an Expedition"],
        league="Standard",
        priority=90,
        notes="Review before investing.",
    )
    store.update_research_task(
        task["id"],
        status="ready_for_review",
        notes="Fresh matching snapshot available.",
    )

    reopened = MarketStore(database)
    restored = reopened.list_research_tasks()

    assert len(restored) == 1
    assert restored[0]["id"] == task["id"]
    assert restored[0]["status"] == "ready_for_review"
    assert restored[0]["notes"] == "Fresh matching snapshot available."
    assert restored[0]["tier"] == 15
