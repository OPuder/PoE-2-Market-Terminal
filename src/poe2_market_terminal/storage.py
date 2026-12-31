"""Small SQLite persistence layer for market snapshots."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .market import MarketObservation


class MarketStore:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS market_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    source_id TEXT,
                    league TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    price_amount REAL NOT NULL,
                    price_currency TEXT NOT NULL,
                    divine_value REAL,
                    price_kind TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_market_item_time
                ON market_observations (league, item_name, observed_at)
                """
            )

    def add_observation(self, observation: MarketObservation) -> int:
        payload = observation.model_dump_json()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO market_observations (
                    source, source_id, league, item_name, category,
                    price_amount, price_currency, divine_value,
                    price_kind, observed_at, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    observation.source,
                    observation.source_id,
                    observation.league,
                    observation.item_name,
                    observation.category.value,
                    observation.price_amount,
                    observation.price_currency,
                    observation.divine_value,
                    observation.price_kind.value,
                    observation.observed_at.isoformat(),
                    payload,
                ),
            )
            return int(cursor.lastrowid)

    def recent_observations(self, limit: int = 100) -> list[MarketObservation]:
        if not 1 <= limit <= 10_000:
            raise ValueError("limit must be between 1 and 10000")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM market_observations "
                "ORDER BY observed_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [MarketObservation.model_validate_json(row["payload"]) for row in rows]

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM market_observations"
            ).fetchone()
        return int(row["total"])
