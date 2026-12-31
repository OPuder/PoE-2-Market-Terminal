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
