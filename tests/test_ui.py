from fastapi.testclient import TestClient

from poe2_market_terminal.main import app

client = TestClient(app)


def test_dashboard_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "Market explorer" in response.text
    assert "See the market." in response.text


def test_dashboard_assets_are_served():
    response = client.get("/assets/styles.css")
    assert response.status_code == 200
    assert ".app-shell" in response.text


def test_dashboard_api_health_is_available():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_settings_exposes_database_backup_and_restore_controls():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'href="/api/data/backup"' in dashboard.text
    assert 'id="database-restore-form"' in dashboard.text
    assert 'id="database-restore-feedback"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/data/restore"' in script.text


def test_crafting_workspace_exposes_exact_mod_market_context():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'name="target_mods"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "price_observations" in script.text
    assert "Observed market context" in script.text
    assert "target_mods:" in script.text
    assert "market_price_quote_currency" in script.text
    assert "market_price_age_hours" in script.text


def test_alert_watchlist_displays_last_observed_market_context():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "alert.last_observed" in script.text
    assert "Last seen:" in script.text
    assert "No matching listing or completed-trade observation stored." in script.text
