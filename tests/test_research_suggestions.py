from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import PriceKind
from poe2_market_terminal.mod_valuation import ModComboObservation
from poe2_market_terminal.research_suggestions import suggest_research_candidates
from poe2_market_terminal.storage import MarketStore


def observation(
    *,
    base="Waystone",
    family="waystone",
    tier=15,
    mods=None,
    source="poe.ninja",
    league="Standard",
    kind=PriceKind.LISTING,
    currency="Divine",
    divine=4.0,
    observed_at=None,
):
    return ModComboObservation(
        source=source,
        league=league,
        item_base=base,
        item_family=family,
        tier=tier,
        mods=mods or ["Expedition"],
        price_amount=4,
        price_currency=currency,
        divine_value=divine,
        price_kind=kind,
        observed_at=observed_at or datetime.now(UTC),
    )


def test_suggestions_prioritize_stale_and_low_sample_without_pooling_sources():
    now = datetime.now(UTC)
    rows = [
        observation(base="Old Waystone", observed_at=now - timedelta(hours=60)),
        observation(base="Thin Waystone", observed_at=now - timedelta(hours=2)),
        observation(base="Thin Waystone", observed_at=now - timedelta(hours=1)),
        observation(
            base="Thin Waystone",
            source="manual verified",
            observed_at=now - timedelta(minutes=5),
        ),
        observation(
            base="Unpriced Tablet",
            family="tablet",
            currency="Chaos",
            divine=None,
            observed_at=now - timedelta(minutes=10),
        ),
    ]

    suggestions = suggest_research_candidates(
        rows, [], league="Standard", now=now, max_age_hours=36, min_samples=3
    )

    by_base = {row["item_base"]: row for row in suggestions}
    assert by_base["Old Waystone"]["reason"] == "stale_market_data"
    assert by_base["Old Waystone"]["priority"] == 90
    assert by_base["Thin Waystone"]["reason"] == "low_sample_count"
    assert by_base["Thin Waystone"]["sample_count"] == 2
    assert by_base["Unpriced Tablet"]["reason"] == "unpriced_market_data"
    assert len(suggestions) == 3


def test_suggestions_keep_tier_mod_league_and_price_kind_boundaries():
    now = datetime.now(UTC)
    rows = [
        observation(tier=10, observed_at=now - timedelta(hours=50)),
        observation(tier=15, observed_at=now - timedelta(hours=50)),
        observation(tier=15, league="Hardcore", observed_at=now - timedelta(hours=50)),
        observation(
            tier=15,
            kind=PriceKind.ESTIMATE,
            observed_at=now - timedelta(hours=50),
        ),
        observation(
            tier=15,
            mods=["Expedition", "Bosses"],
            observed_at=now - timedelta(hours=50),
        ),
        observation(tier=None, observed_at=now - timedelta(hours=50)),
    ]

    suggestions = suggest_research_candidates(
        rows, [], league="Standard", now=now, max_age_hours=36
    )

    assert {(row["tier"], tuple(row["mods"])) for row in suggestions} == {
        (10, ("Expedition",)),
        (15, ("Expedition",)),
        (15, ("Bosses", "Expedition")),
    }


def test_suggestions_skip_existing_queue_items_and_future_observations():
    now = datetime.now(UTC)
    row = observation(observed_at=now - timedelta(hours=60))
    existing = [
        {
            "item_family": "waystone",
            "item_base": "Waystone",
            "tier": 15,
            "mods": ["Expedition"],
            "league": "Standard",
            "status": "queued",
        }
    ]
    future = observation(base="Future Waystone", observed_at=now + timedelta(hours=1))

    suggestions = suggest_research_candidates([row, future], existing, league="Standard", now=now)

    assert suggestions == []


def test_research_suggestions_api_uses_active_league_and_returns_evidence(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "research-suggestions.db")
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "_settings_response", lambda: {"active_league": "Standard"})
    store.add_mod_observation(observation(observed_at=datetime.now(UTC) - timedelta(hours=48)))

    response = TestClient(main.app).get("/api/research-queue/suggestions")

    assert response.status_code == 200
    assert response.json()[0]["reason"] == "stale_market_data"
    assert response.json()[0]["latest_source"] == "poe.ninja"
    assert response.json()[0]["price_kind"] == "listing"
    assert response.json()[0]["league"] == "Standard"


def test_research_suggestions_api_validates_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "research-limits.db"))
    monkeypatch.setattr(main, "_settings_response", lambda: {"active_league": "Standard"})

    response = TestClient(main.app).get("/api/research-queue/suggestions?min_samples=0")

    assert response.status_code == 422
