"""FastAPI entry point for the local market terminal."""

from __future__ import annotations

from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import Settings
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
    return {"status": "ok", "version": __version__, "observations": store.count()}


@app.get("/api/market/observations")
def market_observations(limit: int = 100) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in store.recent_observations(limit)]


def run() -> None:
    uvicorn.run("poe2_market_terminal.main:app", host="127.0.0.1", port=8765, reload=False)


if __name__ == "__main__":
    run()
