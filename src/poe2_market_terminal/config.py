"""Application settings and paper-trading risk defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RiskProfile:
    starting_capital_divine: float = 100.0
    max_position_divine: float = 15.0
    max_invested_divine: float = 75.0
    reserve_divine: float = 25.0
    max_loss_per_position_divine: float = 3.0
    max_open_positions: int = 8

    def validate(self) -> None:
        values = (
            self.starting_capital_divine,
            self.max_position_divine,
            self.max_invested_divine,
            self.reserve_divine,
            self.max_loss_per_position_divine,
        )
        if any(value < 0 for value in values):
            raise ValueError("Risk limits and capital values must be non-negative.")
        if self.max_position_divine > self.max_invested_divine:
            raise ValueError("Maximum position cannot exceed maximum invested capital.")
        if self.max_invested_divine + self.reserve_divine > self.starting_capital_divine:
            raise ValueError("Invested capital plus reserve cannot exceed starting capital.")
        if self.max_open_positions < 1:
            raise ValueError("At least one open position must be allowed.")


@dataclass(frozen=True, slots=True)
class Settings:
    data_dir: Path
    database_path: Path
    league: str | None
    refresh_seconds: int
    risk: RiskProfile

    @classmethod
    def from_env(cls) -> "Settings":
        configured_data_dir = os.getenv("POE2_DATA_DIR")
        if configured_data_dir:
            data_dir = Path(configured_data_dir)
        elif os.name == "nt":
            local_app_data = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
            data_dir = local_app_data / "PoE2MarketTerminal"
        else:
            data_dir = Path("./data")
        database_path = Path(os.getenv("POE2_DATABASE_PATH", str(data_dir / "market.db")))
        settings = cls(
            data_dir=data_dir,
            database_path=database_path,
            league=os.getenv("POE2_LEAGUE") or None,
            refresh_seconds=max(60, int(os.getenv("POE2_REFRESH_SECONDS", "3600"))),
            risk=RiskProfile(
                starting_capital_divine=float(
                    os.getenv("POE2_STARTING_CAPITAL_DIVINE", "100")
                )
            ),
        )
        settings.risk.validate()
        return settings
