"""FastAPI entry point for the local market terminal."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import Settings
from .item_import import ItemTextRequest, parse_item_text
from .mod_valuation import (
    ModComboObservation,
    RegexRequest,
    build_stash_regex,
    summarize_mod_observations,
)
from .poe_ninja import PoeNinjaClient
from .storage import MarketStore

settings = Settings.from_env()
store = MarketStore(settings.database_path)
web_dir = Path(__file__).parent / "web"

app = FastAPI(title="PoE 2 Market Terminal", version=__version__)
app.mount("/assets", StaticFiles(directory=web_dir), name="assets")


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(web_dir / "index.html")


@app.get("/api/health")
def health() -> dict[str, str | int]:
    return {
        "status": "ok",
        "version": __version__,
        "observations": store.count(),
        "mod_observations": store.mod_observation_count(),
    }



class PlayerProfileRequest(BaseModel):
    divine_orbs: float = Field(ge=0, le=1_000_000_000)
    exalted_orbs: float = Field(ge=0, le=1_000_000_000)
    chaos_orbs: float = Field(ge=0, le=1_000_000_000)


@app.get("/api/profile")
def get_player_profile() -> dict[str, object]:
    return store.get_player_profile()


@app.put("/api/profile")
def save_player_profile(profile: PlayerProfileRequest) -> dict[str, object]:
    return store.save_player_profile(
        profile.divine_orbs, profile.exalted_orbs, profile.chaos_orbs
    )


@app.get("/api/market/observations")
def market_observations(limit: int = 100) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in store.recent_observations(limit)]


@app.get("/api/mods/valuations")
def mod_valuations(limit: int = 500) -> list[dict[str, object]]:
    observations = store.recent_mod_observations(limit)
    return summarize_mod_observations(observations)


@app.get("/api/sources/poe-ninja/leagues")
def poe_ninja_leagues() -> list[dict[str, str]]:
    try:
        return PoeNinjaClient().leagues()
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/sources/poe-ninja/sync")
def sync_poe_ninja() -> dict[str, object]:
    try:
        client = PoeNinjaClient()
        league = settings.league or client.current_league()
        observations, combinations, category_counts = client.collect(league)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    for observation in observations:
        store.add_observation(observation)
    for combination in combinations:
        store.add_mod_observation(combination)
    return {
        "source": "poe.ninja economy API",
        "league": league,
        "market_observations_added": len(observations),
        "mod_combinations_added": len(combinations),
        "categories": category_counts,
        "price_kind": "listing",
        "rare_items": "Not supplied by the documented public poe.ninja economy API. Paste item text and record a verified asking price in Mod Intelligence.",
    }


@app.post("/api/mods/parse-item")
def parse_mod_item(request: ItemTextRequest) -> dict[str, object]:
    try:
        return parse_item_text(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/mods/observations", status_code=201)
def add_mod_observation(observation: ModComboObservation) -> dict[str, object]:
    observation_id = store.add_mod_observation(observation)
    return {
        "id": observation_id,
        "normalized_divine": observation.normalized_divine(),
        "message": "Observation stored. This is a market observation, not a guaranteed mod value.",
    }


@app.post("/api/mods/regex")
def create_mod_regex(request: RegexRequest) -> dict[str, object]:
    return build_stash_regex(request)


def run() -> None:
    uvicorn.run("poe2_market_terminal.main:app", host="127.0.0.1", port=8765, reload=False)


if __name__ == "__main__":
    run()
