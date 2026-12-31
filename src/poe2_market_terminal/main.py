"""FastAPI entry point for the local market terminal."""

from __future__ import annotations

from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import Settings
from .mod_valuation import (
    ModComboObservation,
    RegexRequest,
    build_stash_regex,
    summarize_mod_observations,
)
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


@app.get("/api/market/observations")
def market_observations(limit: int = 100) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in store.recent_observations(limit)]


@app.get("/api/mods/valuations")
def mod_valuations(limit: int = 500) -> list[dict[str, object]]:
    observations = store.recent_mod_observations(limit)
    return summarize_mod_observations(observations)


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
