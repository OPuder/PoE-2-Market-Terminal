"""SQLite persistence for market snapshots and mod-combination observations."""

from __future__ import annotations

import json
import math
import os
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median

from .alerts import matches_watch_target
from .market import MarketObservation, PriceKind
from .mod_valuation import ModComboObservation


class MarketStore:
    SCHEMA_VERSION = 5

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if schema_version > self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {schema_version} is newer than supported "
                    f"version {self.SCHEMA_VERSION}. Update the application before opening it."
                )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS player_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    divine_orbs REAL NOT NULL DEFAULT 0,
                    exalted_orbs REAL NOT NULL DEFAULT 0,
                    chaos_orbs REAL NOT NULL DEFAULT 0,
                    configured INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    league_selection TEXT NOT NULL DEFAULT 'current',
                    game_mode TEXT NOT NULL DEFAULT 'softcore',
                    hotkey TEXT NOT NULL DEFAULT 'CTRL+SHIFT+D',
                    notifications_enabled INTEGER NOT NULL DEFAULT 1,
                    sound_enabled INTEGER NOT NULL DEFAULT 1,
                    experience_mode TEXT NOT NULL DEFAULT 'guided',
                    league_start_guide_enabled INTEGER NOT NULL DEFAULT 1,
                    hotkey_status TEXT NOT NULL DEFAULT 'not_started',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            settings_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(app_settings)")
            }
            for column, declaration in (
                ("experience_mode", "TEXT NOT NULL DEFAULT 'guided'"),
                ("league_start_guide_enabled", "INTEGER NOT NULL DEFAULT 1"),
            ):
                if column not in settings_columns:
                    connection.execute(
                        f"ALTER TABLE app_settings ADD COLUMN {column} {declaration}"
                    )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_wallet (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    initial_divine REAL NOT NULL,
                    initial_exalted REAL NOT NULL,
                    initial_chaos REAL NOT NULL,
                    divine_balance REAL NOT NULL,
                    exalted_balance REAL NOT NULL,
                    chaos_balance REAL NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mod_research_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_family TEXT NOT NULL,
                    item_base TEXT NOT NULL,
                    tier INTEGER NOT NULL,
                    mods_json TEXT NOT NULL,
                    mods_key TEXT NOT NULL,
                    league TEXT NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 50,
                    reason TEXT NOT NULL DEFAULT 'manual',
                    status TEXT NOT NULL DEFAULT 'queued',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    reviewed_at TEXT,
                    UNIQUE(item_family, item_base, tier, league, mods_key)
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS crafting_recipes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    request_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_risk_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    preset TEXT NOT NULL DEFAULT 'balanced',
                    reserve_mode TEXT NOT NULL DEFAULT 'amount',
                    reserve_value REAL NOT NULL DEFAULT 25,
                    max_position_divine REAL NOT NULL DEFAULT 15,
                    max_invested_divine REAL NOT NULL DEFAULT 75,
                    max_loss_per_position_divine REAL NOT NULL DEFAULT 3,
                    max_open_positions INTEGER NOT NULL DEFAULT 8,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL CHECK (action IN ('buy', 'sell')),
                    item_name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    unit_price REAL NOT NULL,
                    price_currency TEXT NOT NULL,
                    divine_rate REAL NOT NULL,
                    total_divine REAL NOT NULL,
                    realized_pnl_divine REAL,
                    fx_source TEXT NOT NULL DEFAULT 'legacy/unknown',
                    fx_price_kind TEXT NOT NULL DEFAULT 'unknown',
                    fx_observed_at TEXT,
                    fx_league TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            transaction_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(paper_transactions)")
            }
            for column, definition in (
                ("fx_source", "TEXT NOT NULL DEFAULT 'legacy/unknown'"),
                ("fx_price_kind", "TEXT NOT NULL DEFAULT 'unknown'"),
                ("fx_observed_at", "TEXT"),
                ("fx_league", "TEXT NOT NULL DEFAULT ''"),
            ):
                if column not in transaction_columns:
                    connection.execute(
                        f"ALTER TABLE paper_transactions ADD COLUMN {column} {definition}"
                    )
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
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS price_alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_query TEXT NOT NULL,
                    league TEXT NOT NULL,
                    target_divine REAL NOT NULL,
                    max_age_hours INTEGER NOT NULL DEFAULT 24,
                    price_kind TEXT NOT NULL DEFAULT 'any',
                    item_base TEXT NOT NULL DEFAULT '',
                    item_family TEXT NOT NULL DEFAULT '',
                    tier INTEGER,
                    mods_json TEXT NOT NULL DEFAULT '[]',
                    mods_match TEXT NOT NULL DEFAULT 'contains',
                    watch_type TEXT NOT NULL DEFAULT 'item',
                    min_discount_pct REAL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    armed INTEGER NOT NULL DEFAULT 1,
                    expires_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            alert_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(price_alerts)")
            }
            for column, definition in (
                ("item_base", "TEXT NOT NULL DEFAULT ''"),
                ("item_family", "TEXT NOT NULL DEFAULT ''"),
                ("tier", "INTEGER"),
                ("mods_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("mods_match", "TEXT NOT NULL DEFAULT 'contains'"),
                ("watch_type", "TEXT NOT NULL DEFAULT 'item'"),
                ("min_discount_pct", "REAL"),
            ):
                if column not in alert_columns:
                    connection.execute(f"ALTER TABLE price_alerts ADD COLUMN {column} {definition}")

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS price_alert_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER NOT NULL REFERENCES price_alerts(id) ON DELETE CASCADE,
                    observation_id INTEGER NOT NULL,
                    item_name TEXT NOT NULL,
                    league TEXT NOT NULL,
                    price_divine REAL NOT NULL,
                    price_kind TEXT NOT NULL,
                    source TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    historical_median_divine REAL,
                    discount_pct REAL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    read_at TEXT,
                    UNIQUE(alert_id, observation_id)
                )
                """
            )
            event_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(price_alert_events)")
            }
            for column in ("historical_median_divine", "discount_pct"):
                if column not in event_columns:
                    connection.execute(f"ALTER TABLE price_alert_events ADD COLUMN {column} REAL")

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_price_alert_events_created
                ON price_alert_events (created_at DESC, id DESC)
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mod_combo_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_base TEXT NOT NULL,
                    league TEXT NOT NULL,
                    source TEXT NOT NULL,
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
                CREATE INDEX IF NOT EXISTS idx_mod_combo_base_league_time
                ON mod_combo_observations (item_base, league, observed_at)
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS farm_research_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    activity_name TEXT NOT NULL,
                    league TEXT NOT NULL,
                    runs_completed INTEGER NOT NULL,
                    net_result_divine REAL,
                    request_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_farm_research_runs_updated
                ON farm_research_runs (updated_at DESC, id DESC)
                """
            )

            # Version 4 adds persistent, backup-compatible farm research samples.
            connection.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")

    def backup_to(self, destination: str | Path) -> Path:
        """Create a consistent SQLite snapshot, including committed WAL content."""
        target_path = Path(destination)
        if target_path.resolve() == self.database_path.resolve():
            raise ValueError("Backup destination must differ from the live database.")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        source = self._connect()
        target = sqlite3.connect(target_path)
        try:
            source.backup(target)
            integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError(f"Database backup failed integrity check: {integrity}")
            target.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
        finally:
            target.close()
            source.close()
        return target_path

    def restore_from(self, source_path: str | Path) -> Path | None:
        """Validate/migrate a backup before atomic replacement; keep a safety copy."""
        source_file = Path(source_path)
        if not source_file.is_file():
            raise ValueError("Backup file does not exist.")
        if source_file.resolve() == self.database_path.resolve():
            raise ValueError("Restore source must differ from the live database.")
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        staged = self.database_path.with_name(f".{self.database_path.name}.restore-{stamp}.tmp")
        safety_backup: Path | None = None
        try:
            source = sqlite3.connect(f"{source_file.resolve().as_uri()}?mode=ro", uri=True)
            target = sqlite3.connect(staged)
            try:
                tables = {
                    str(row[0])
                    for row in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
                }
                required = {"player_profile", "app_settings", "paper_wallet", "market_observations"}
                if not required.issubset(tables):
                    raise ValueError("File is not a recognized PoE 2 Market Terminal database.")
                version = int(source.execute("PRAGMA user_version").fetchone()[0])
                if version > self.SCHEMA_VERSION:
                    raise ValueError(
                        f"Backup schema version {version} is newer than supported "
                        f"version {self.SCHEMA_VERSION}."
                    )
                source.backup(target)
                integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise ValueError(f"Backup integrity check failed: {integrity}")
            finally:
                target.close()
                source.close()

            MarketStore(staged)
            check = sqlite3.connect(staged)
            try:
                integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
                version = int(check.execute("PRAGMA user_version").fetchone()[0])
                if integrity != "ok" or version != self.SCHEMA_VERSION:
                    raise ValueError("Restored database failed post-migration validation.")
            finally:
                check.close()

            if self.database_path.exists():
                safety_backup = self.database_path.with_name(
                    f"{self.database_path.name}.pre-restore-{stamp}.bak"
                )
                self.backup_to(safety_backup)
            os.replace(staged, self.database_path)
            return safety_backup
        except sqlite3.DatabaseError as exc:
            raise ValueError(f"Backup is not a valid SQLite database: {exc}") from exc
        finally:
            for candidate in (staged, Path(f"{staged}-wal"), Path(f"{staged}-shm")):
                try:
                    candidate.unlink(missing_ok=True)
                except OSError:
                    pass

    def add_observation(self, observation: MarketObservation) -> int:
        observation_id, _ = self.add_observation_if_new(observation)
        return observation_id

    def add_observation_if_new(self, observation: MarketObservation) -> tuple[int, bool]:
        """Persist a new payload once; identical repeated snapshots are idempotent."""
        payload = observation.model_dump_json()
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT id FROM market_observations WHERE payload = ? ORDER BY id LIMIT 1",
                (payload,),
            ).fetchone()
            if existing is not None:
                return int(existing["id"]), False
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
            observation_id = int(cursor.lastrowid)
            self._evaluate_price_alerts(connection, observation_id, observation)
            return observation_id, True

    @staticmethod
    def _evaluate_price_alerts(
        connection: sqlite3.Connection,
        observation_id: int,
        observation: MarketObservation,
    ) -> None:
        # Only fresh, priced listings or completed trades can trigger an alert.
        if observation.price_kind.value not in {"listing", "completed_trade"}:
            return
        price_divine = observation.normalized_divine()
        if price_divine is None:
            return
        observed_at = observation.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        now = datetime.now(UTC)
        age_hours = (now - observed_at.astimezone(UTC)).total_seconds() / 3600
        if age_hours < -0.05:
            return
        rows = connection.execute("SELECT * FROM price_alerts WHERE enabled = 1").fetchall()
        for alert in rows:
            if alert["expires_at"]:
                try:
                    if datetime.fromisoformat(str(alert["expires_at"])) <= now:
                        connection.execute(
                            """
                            UPDATE price_alerts
                            SET enabled = 0, updated_at = CURRENT_TIMESTAMP
                            WHERE id = ?
                            """,
                            (alert["id"],),
                        )
                        continue
                except ValueError:
                    continue
            if str(alert["watch_type"]) == "currency" and observation.category.value != "currency":
                continue
            if str(alert["watch_type"]) == "item" and observation.category.value == "currency":
                continue
            if str(alert["league"]).casefold() != observation.league.casefold():
                continue
            if str(alert["item_query"]).casefold() not in observation.item_name.casefold():
                continue
            alert_base = str(alert["item_base"]).casefold()
            observed_base = str(observation.item_base or "").casefold()
            if alert_base and alert_base != observed_base:
                continue
            alert_family = str(alert["item_family"]).casefold()
            observed_family = str(observation.item_family or "").casefold()
            if alert_family and alert_family != observed_family:
                continue
            if alert["tier"] is not None and int(alert["tier"]) != observation.tier:
                continue
            required_mods = {str(mod).strip().casefold() for mod in json.loads(alert["mods_json"])}
            observed_mods = {str(mod).strip().casefold() for mod in observation.mods}
            if required_mods:
                if alert["mods_match"] == "exact" and observed_mods != required_mods:
                    continue
                if alert["mods_match"] == "contains" and not required_mods.issubset(observed_mods):
                    continue
            if alert["price_kind"] != "any" and alert["price_kind"] != observation.price_kind.value:
                continue
            if age_hours > int(alert["max_age_hours"]):
                continue
            if price_divine > float(alert["target_divine"]):
                if not bool(alert["armed"]):
                    connection.execute(
                        """
                        UPDATE price_alerts
                        SET armed = 1, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                        """,
                        (alert["id"],),
                    )
                continue
            min_discount_pct = alert["min_discount_pct"]
            historical_median = None
            discount_pct = None
            if min_discount_pct is not None:
                historical_median = MarketStore._watch_history_median(
                    connection, alert, observation, observation_id, observed_at
                )
                if historical_median is None:
                    continue
                discount_pct = (historical_median - price_divine) / historical_median * 100
                if discount_pct < float(min_discount_pct):
                    if not bool(alert["armed"]):
                        connection.execute(
                            "UPDATE price_alerts SET armed = 1, updated_at = CURRENT_TIMESTAMP "
                            "WHERE id = ?",
                            (alert["id"],),
                        )
                    continue
            if not bool(alert["armed"]):
                continue
            connection.execute(
                """
                INSERT OR IGNORE INTO price_alert_events (
                    alert_id, observation_id, item_name, league, price_divine,
                    price_kind, source, observed_at, historical_median_divine, discount_pct
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert["id"],
                    observation_id,
                    observation.item_name,
                    observation.league,
                    price_divine,
                    observation.price_kind.value,
                    observation.source,
                    observed_at.isoformat(),
                    historical_median,
                    discount_pct,
                ),
            )
            connection.execute(
                "UPDATE price_alerts SET armed = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (alert["id"],),
            )

    @staticmethod
    def _watch_history_median(
        connection: sqlite3.Connection,
        alert: sqlite3.Row,
        observation: MarketObservation,
        observation_id: int,
        observed_at: datetime,
    ) -> float | None:
        """Median of up to 7 days of prior comparable observations, split by price kind."""
        rows = connection.execute(
            """
            SELECT id, payload FROM market_observations
            WHERE league = ? AND category = ? AND price_kind = ? AND id < ?
            ORDER BY id DESC LIMIT 500
            """,
            (
                observation.league,
                observation.category.value,
                observation.price_kind.value,
                observation_id,
            ),
        ).fetchall()
        alert_match = {
            "item_query": str(alert["item_query"]),
            "league": str(alert["league"]),
            "price_kind": observation.price_kind.value,
            "item_base": str(alert["item_base"]),
            "item_family": str(alert["item_family"]),
            "tier": alert["tier"],
            "mods": json.loads(alert["mods_json"]),
            "mods_match": str(alert["mods_match"]),
            "watch_type": str(alert["watch_type"]),
        }
        prices: list[float] = []
        for row in rows:
            try:
                prior = MarketObservation.model_validate_json(row["payload"])
            except (ValueError, TypeError):
                continue
            prior_at = prior.observed_at
            if prior_at.tzinfo is None:
                prior_at = prior_at.replace(tzinfo=UTC)
            age_hours = (observed_at - prior_at.astimezone(UTC)).total_seconds() / 3600
            if not 0 < age_hours <= 168:
                continue
            if not matches_watch_target(alert_match, prior):
                continue
            prior_price = prior.normalized_divine()
            if prior_price is not None and math.isfinite(prior_price) and prior_price > 0:
                prices.append(prior_price)
        return float(median(prices)) if len(prices) >= 3 else None

    @staticmethod
    def _price_alert_dict(row: sqlite3.Row) -> dict[str, object]:
        return {
            "id": int(row["id"]),
            "item_query": str(row["item_query"]),
            "league": str(row["league"]),
            "target_divine": float(row["target_divine"]),
            "max_age_hours": int(row["max_age_hours"]),
            "price_kind": str(row["price_kind"]),
            "item_base": str(row["item_base"]),
            "item_family": str(row["item_family"]),
            "tier": row["tier"],
            "mods": json.loads(row["mods_json"]),
            "mods_match": str(row["mods_match"]),
            "watch_type": str(row["watch_type"]),
            "min_discount_pct": (
                float(row["min_discount_pct"]) if row["min_discount_pct"] is not None else None
            ),
            "enabled": bool(row["enabled"]),
            "armed": bool(row["armed"]),
            "expires_at": row["expires_at"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create_price_alert(
        self,
        *,
        item_query: str,
        league: str,
        target_divine: float,
        max_age_hours: int = 24,
        price_kind: str = "any",
        item_base: str = "",
        item_family: str = "",
        tier: int | None = None,
        mods: list[str] | None = None,
        mods_match: str = "contains",
        watch_type: str = "item",
        min_discount_pct: float | None = None,
        expires_in_days: int | None = None,
    ) -> dict[str, object]:
        clean_query = item_query.strip()
        clean_league = league.strip()
        if not clean_query or not clean_league:
            raise ValueError("Item search and league are required.")
        if target_divine <= 0 or not 1 <= max_age_hours <= 720:
            raise ValueError("Target must be positive and maximum data age must be 1–720 hours.")
        if price_kind not in {"any", "listing", "completed_trade"}:
            raise ValueError("Unsupported alert price type.")
        if min_discount_pct is not None and not 0 < min_discount_pct <= 95:
            raise ValueError(
                "Historical discount threshold must be greater than 0 and at most 95%."
            )
        if watch_type not in {"item", "currency"}:
            raise ValueError("Watch type must be item or currency.")
        if watch_type == "currency" and (
            item_base.strip() or item_family or tier is not None or mods
        ):
            raise ValueError("Currency watches cannot include item-specific filters.")
        if item_family not in {"", "equipment", "tablet", "waystone"}:
            raise ValueError("Invalid item family.")
        if tier is not None and not 1 <= tier <= 20:
            raise ValueError("Tier must be between 1 and 20.")
        if mods_match not in {"contains", "exact"}:
            raise ValueError("Modifier matching must be contains or exact.")
        clean_mods = list(
            dict.fromkeys(str(mod).strip() for mod in (mods or []) if str(mod).strip())
        )
        if len(clean_mods) > 12 or any(len(mod) > 200 for mod in clean_mods):
            raise ValueError("Use up to 12 modifier lines, each no longer than 200 characters.")
        if expires_in_days is not None and not 1 <= expires_in_days <= 365:
            raise ValueError("Alert expiry must be between 1 and 365 days.")
        expires_at = (
            (datetime.now(UTC) + timedelta(days=expires_in_days)).isoformat()
            if expires_in_days is not None
            else None
        )
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO price_alerts (
                    item_query, league, target_divine, max_age_hours,
                    price_kind, item_base, item_family, tier, mods_json, mods_match,
                    watch_type, min_discount_pct, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_query,
                    clean_league,
                    target_divine,
                    max_age_hours,
                    price_kind,
                    item_base.strip(),
                    item_family,
                    tier,
                    json.dumps(clean_mods),
                    mods_match,
                    watch_type,
                    min_discount_pct,
                    expires_at,
                ),
            )
            row = connection.execute(
                "SELECT * FROM price_alerts WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return self._price_alert_dict(row)

    def list_price_alerts(self) -> list[dict[str, object]]:
        with self._connect() as connection:
            connection.execute(
                "UPDATE price_alerts SET enabled = 0 WHERE enabled = 1 "
                "AND expires_at IS NOT NULL AND expires_at <= ?",
                (datetime.now(UTC).isoformat(),),
            )
            rows = connection.execute(
                "SELECT * FROM price_alerts ORDER BY enabled DESC, created_at DESC, id DESC"
            ).fetchall()
        return [self._price_alert_dict(row) for row in rows]

    def update_price_alert(self, alert_id: int, *, enabled: bool) -> dict[str, object] | None:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE price_alerts
                SET enabled = ?, armed = CASE WHEN ? = 1 THEN 1 ELSE armed END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (int(enabled), int(enabled), alert_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM price_alerts WHERE id = ?", (alert_id,)
            ).fetchone()
        return self._price_alert_dict(row)

    def delete_price_alert(self, alert_id: int) -> bool:
        with self._connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            cursor = connection.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
            return cursor.rowcount > 0

    def count_unread_price_alert_events(self) -> int:
        """Return the full unread-event count, independent of history pagination."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM price_alert_events WHERE read_at IS NULL"
            ).fetchone()
        return int(row["count"])

    def list_price_alert_events(
        self, *, limit: int = 100, unread_only: bool = False
    ) -> list[dict[str, object]]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        query = """
            SELECT e.*, a.item_query, a.target_divine
            FROM price_alert_events e
            JOIN price_alerts a ON a.id = e.alert_id
        """
        if unread_only:
            query += " WHERE e.read_at IS NULL"
        query += " ORDER BY e.created_at DESC, e.id DESC LIMIT ?"
        with self._connect() as connection:
            rows = connection.execute(query, (limit,)).fetchall()
        return [
            {
                "id": int(row["id"]),
                "alert_id": int(row["alert_id"]),
                "item_query": str(row["item_query"]),
                "item_name": str(row["item_name"]),
                "league": str(row["league"]),
                "price_divine": float(row["price_divine"]),
                "target_divine": float(row["target_divine"]),
                "price_kind": str(row["price_kind"]),
                "historical_median_divine": (
                    float(row["historical_median_divine"])
                    if row["historical_median_divine"] is not None
                    else None
                ),
                "discount_pct": (
                    float(row["discount_pct"]) if row["discount_pct"] is not None else None
                ),
                "source": str(row["source"]),
                "observed_at": str(row["observed_at"]),
                "created_at": str(row["created_at"]),
                "read": row["read_at"] is not None,
            }
            for row in rows
        ]

    def mark_price_alert_event_read(self, event_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE price_alert_events SET read_at = CURRENT_TIMESTAMP WHERE id = ?",
                (event_id,),
            )
            return cursor.rowcount > 0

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

    def add_mod_observation(self, observation: ModComboObservation) -> int:
        observation_id, _ = self.add_mod_observation_if_new(observation)
        return observation_id

    def add_mod_observation_if_new(self, observation: ModComboObservation) -> tuple[int, bool]:
        """Persist a new mod-combination payload once across repeated syncs."""
        payload = observation.model_dump_json()
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT id FROM mod_combo_observations WHERE payload = ? ORDER BY id LIMIT 1",
                (payload,),
            ).fetchone()
            if existing is not None:
                return int(existing["id"]), False
            cursor = connection.execute(
                """
                INSERT INTO mod_combo_observations (
                    item_base, league, source, price_amount, price_currency,
                    divine_value, price_kind, observed_at, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    observation.item_base,
                    observation.league,
                    observation.source,
                    observation.price_amount,
                    observation.price_currency,
                    observation.divine_value,
                    observation.price_kind.value,
                    observation.observed_at.isoformat(),
                    payload,
                ),
            )
            return int(cursor.lastrowid), True

    def recent_mod_observations(self, limit: int = 500) -> list[ModComboObservation]:
        if not 1 <= limit <= 10_000:
            raise ValueError("limit must be between 1 and 10000")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM mod_combo_observations "
                "ORDER BY observed_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [ModComboObservation.model_validate_json(row["payload"]) for row in rows]

    def mod_observation_count(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM mod_combo_observations"
            ).fetchone()
        return int(row["total"])

    def get_player_profile(self) -> dict[str, object]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT divine_orbs, exalted_orbs, chaos_orbs, configured, updated_at "
                "FROM player_profile WHERE id = 1"
            ).fetchone()
        if row is None:
            return {
                "divine_orbs": 0.0,
                "exalted_orbs": 0.0,
                "chaos_orbs": 0.0,
                "configured": False,
                "updated_at": None,
            }
        return {
            "divine_orbs": float(row["divine_orbs"]),
            "exalted_orbs": float(row["exalted_orbs"]),
            "chaos_orbs": float(row["chaos_orbs"]),
            "configured": bool(row["configured"]),
            "updated_at": row["updated_at"],
        }

    def save_player_profile(
        self, divine_orbs: float, exalted_orbs: float, chaos_orbs: float
    ) -> dict[str, object]:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO player_profile (
                    id, divine_orbs, exalted_orbs, chaos_orbs, configured, updated_at
                ) VALUES (1, ?, ?, ?, 1, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    divine_orbs = excluded.divine_orbs,
                    exalted_orbs = excluded.exalted_orbs,
                    chaos_orbs = excluded.chaos_orbs,
                    configured = 1,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (divine_orbs, exalted_orbs, chaos_orbs),
            )
        return self.get_player_profile()

    def get_app_settings(self) -> dict[str, object]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT league_selection, game_mode, hotkey, notifications_enabled, "
                "sound_enabled, experience_mode, league_start_guide_enabled, "
                "hotkey_status, updated_at FROM app_settings WHERE id = 1"
            ).fetchone()
        if row is None:
            return {
                "league_selection": "current",
                "game_mode": "softcore",
                "hotkey": "CTRL+SHIFT+D",
                "notifications_enabled": True,
                "sound_enabled": True,
                "experience_mode": "guided",
                "league_start_guide_enabled": True,
                "hotkey_status": "not_started",
                "updated_at": None,
            }
        return {
            "league_selection": str(row["league_selection"]),
            "game_mode": str(row["game_mode"]),
            "hotkey": str(row["hotkey"]),
            "notifications_enabled": bool(row["notifications_enabled"]),
            "sound_enabled": bool(row["sound_enabled"]),
            "experience_mode": str(row["experience_mode"]),
            "league_start_guide_enabled": bool(row["league_start_guide_enabled"]),
            "hotkey_status": str(row["hotkey_status"]),
            "updated_at": row["updated_at"],
        }

    def save_app_settings(
        self,
        *,
        league_selection: str,
        game_mode: str,
        hotkey: str,
        notifications_enabled: bool,
        sound_enabled: bool,
        experience_mode: str = "guided",
        league_start_guide_enabled: bool = True,
    ) -> dict[str, object]:
        with self._connect() as connection:
            previous = connection.execute(
                "SELECT hotkey, hotkey_status FROM app_settings WHERE id = 1"
            ).fetchone()
            if previous is None:
                hotkey_status = "not_started"
            elif previous["hotkey"] != hotkey:
                hotkey_status = "restart_required"
            else:
                hotkey_status = str(previous["hotkey_status"])
            connection.execute(
                """
                INSERT INTO app_settings (
                    id, league_selection, game_mode, hotkey,
                    notifications_enabled, sound_enabled, experience_mode,
                    league_start_guide_enabled, hotkey_status, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    league_selection = excluded.league_selection,
                    game_mode = excluded.game_mode,
                    hotkey = excluded.hotkey,
                    notifications_enabled = excluded.notifications_enabled,
                    sound_enabled = excluded.sound_enabled,
                    experience_mode = excluded.experience_mode,
                    league_start_guide_enabled = excluded.league_start_guide_enabled,
                    hotkey_status = excluded.hotkey_status,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    league_selection,
                    game_mode,
                    hotkey,
                    int(notifications_enabled),
                    int(sound_enabled),
                    experience_mode,
                    int(league_start_guide_enabled),
                    hotkey_status,
                ),
            )
        return self.get_app_settings()

    def set_hotkey_status(self, status: str) -> None:
        allowed = {"not_started", "registered", "conflict", "unsupported"}
        if status not in allowed:
            raise ValueError("Invalid hotkey status.")
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO app_settings (id, hotkey_status)
                VALUES (1, ?)
                ON CONFLICT(id) DO UPDATE SET hotkey_status = excluded.hotkey_status
                """,
                (status,),
            )

    def add_research_task(
        self,
        *,
        item_family: str,
        item_base: str,
        tier: int,
        mods: list[str],
        league: str,
        priority: int = 50,
        reason: str = "manual",
        notes: str = "",
    ) -> dict[str, object]:
        normalized_mods = sorted({mod.strip() for mod in mods if mod.strip()}, key=str.casefold)
        mods_json = json.dumps(normalized_mods, ensure_ascii=False)
        mods_key = json.dumps([mod.casefold() for mod in normalized_mods], ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO mod_research_queue (
                    item_family, item_base, tier, mods_json, mods_key, league,
                    priority, reason, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_family, item_base, tier, league, mods_key) DO UPDATE SET
                    priority = MAX(mod_research_queue.priority, excluded.priority),
                    reason = excluded.reason,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    item_family,
                    item_base.strip(),
                    tier,
                    mods_json,
                    mods_key,
                    league.strip(),
                    priority,
                    reason,
                    notes,
                ),
            )
            row = connection.execute(
                """
                SELECT id, item_family, item_base, tier, mods_json, league,
                       priority, reason, status, notes, created_at, updated_at, reviewed_at
                FROM mod_research_queue
                WHERE item_family = ? AND item_base = ? AND tier = ? AND league = ? AND mods_key = ?
                """,
                (item_family, item_base.strip(), tier, league.strip(), mods_key),
            ).fetchone()
        return self._research_task_dict(row)

    @staticmethod
    def _research_task_dict(row: sqlite3.Row) -> dict[str, object]:
        return {
            "id": int(row["id"]),
            "item_family": str(row["item_family"]),
            "item_base": str(row["item_base"]),
            "tier": int(row["tier"]),
            "mods": json.loads(row["mods_json"]),
            "league": str(row["league"]),
            "priority": int(row["priority"]),
            "reason": str(row["reason"]),
            "status": str(row["status"]),
            "notes": str(row["notes"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "reviewed_at": row["reviewed_at"],
        }

    def list_research_tasks(self, status: str | None = None) -> list[dict[str, object]]:
        with self._connect() as connection:
            if status:
                rows = connection.execute(
                    """
                    SELECT id, item_family, item_base, tier, mods_json, league,
                           priority, reason, status, notes, created_at, updated_at, reviewed_at
                    FROM mod_research_queue WHERE status = ?
                    ORDER BY priority DESC, updated_at DESC
                    """,
                    (status,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id, item_family, item_base, tier, mods_json, league,
                           priority, reason, status, notes, created_at, updated_at, reviewed_at
                    FROM mod_research_queue
                    ORDER BY priority DESC, updated_at DESC
                    """
                ).fetchall()
        return [self._research_task_dict(row) for row in rows]

    def refresh_research_tasks_from_observations(
        self,
        observations: list[ModComboObservation],
        *,
        now: datetime | None = None,
        max_age_hours: int = 36,
        mark_missing_stale: bool = True,
    ) -> dict[str, int]:
        """Advance exact research tasks only when matching fresh market evidence exists."""
        if not 1 <= max_age_hours <= 720:
            raise ValueError("max_age_hours must be between 1 and 720")
        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)
        else:
            current_time = current_time.astimezone(UTC)
        cutoff = current_time - timedelta(hours=max_age_hours)
        available: set[tuple[str, str, int, str, tuple[str, ...]]] = set()
        for observation in observations:
            if observation.price_kind not in {PriceKind.LISTING, PriceKind.COMPLETED_TRADE}:
                continue
            observed_at = observation.observed_at
            if observed_at.tzinfo is None:
                observed_at = observed_at.replace(tzinfo=UTC)
            else:
                observed_at = observed_at.astimezone(UTC)
            if observed_at < cutoff or observed_at > current_time + timedelta(minutes=5):
                continue
            available.add(
                (
                    observation.item_family.casefold(),
                    observation.item_base.casefold(),
                    observation.tier or 0,
                    observation.league.casefold(),
                    tuple(sorted(mod.casefold() for mod in observation.mods)),
                )
            )

        promoted = 0
        marked_stale = 0
        for task in self.list_research_tasks():
            status = str(task["status"])
            if status in {"observed", "failed"}:
                continue
            key = (
                str(task["item_family"]).casefold(),
                str(task["item_base"]).casefold(),
                int(task["tier"]),
                str(task["league"]).casefold(),
                tuple(sorted(str(mod).casefold() for mod in task["mods"])),
            )
            has_fresh_match = key in available
            if has_fresh_match and status in {"queued", "stale"}:
                self.update_research_task(int(task["id"]), status="ready_for_review")
                promoted += 1
            elif mark_missing_stale and not has_fresh_match and status == "ready_for_review":
                self.update_research_task(int(task["id"]), status="stale")
                marked_stale += 1
        return {"ready_for_review": promoted, "stale": marked_stale}

    def update_research_task(
        self, task_id: int, *, status: str, notes: str | None = None
    ) -> dict[str, object] | None:
        allowed = {"queued", "ready_for_review", "observed", "stale", "failed"}
        if status not in allowed:
            raise ValueError("Invalid research queue status.")
        with self._connect() as connection:
            if notes is None:
                cursor = connection.execute(
                    """
                    UPDATE mod_research_queue
                    SET status = ?, updated_at = CURRENT_TIMESTAMP,
                        reviewed_at = CASE WHEN ? = 'observed'
                                           THEN CURRENT_TIMESTAMP ELSE reviewed_at END
                    WHERE id = ?
                    """,
                    (status, status, task_id),
                )
            else:
                cursor = connection.execute(
                    """
                    UPDATE mod_research_queue
                    SET status = ?, notes = ?, updated_at = CURRENT_TIMESTAMP,
                        reviewed_at = CASE WHEN ? IN ('ready_for_review', 'observed')
                                           THEN CURRENT_TIMESTAMP ELSE reviewed_at END
                    WHERE id = ?
                    """,
                    (status, notes, status, task_id),
                )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                """
                SELECT id, item_family, item_base, tier, mods_json, league,
                       priority, reason, status, notes, created_at, updated_at, reviewed_at
                FROM mod_research_queue WHERE id = ?
                """,
                (task_id,),
            ).fetchone()
        return self._research_task_dict(row)

    def delete_research_task(self, task_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM mod_research_queue WHERE id = ?", (task_id,))
            return cursor.rowcount > 0

    @staticmethod
    def _farm_research_run_dict(row: sqlite3.Row) -> dict[str, object]:
        return {
            "id": int(row["id"]),
            "activity_name": str(row["activity_name"]),
            "league": str(row["league"]),
            "runs_completed": int(row["runs_completed"]),
            "net_result_divine": (
                float(row["net_result_divine"]) if row["net_result_divine"] is not None else None
            ),
            "request": json.loads(row["request_json"]),
            "result": json.loads(row["result_json"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }

    def list_farm_research_runs(self, *, limit: int = 100) -> list[dict[str, object]]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM farm_research_runs ORDER BY updated_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._farm_research_run_dict(row) for row in rows]

    def create_farm_research_run(
        self, request: dict[str, object], result: dict[str, object]
    ) -> dict[str, object]:
        request_json = json.dumps(request, ensure_ascii=False, sort_keys=True, allow_nan=False)
        result_json = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO farm_research_runs (
                    activity_name, league, runs_completed, net_result_divine,
                    request_json, result_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(request["activity_name"]),
                    str(request["league"]),
                    int(request["runs_completed"]),
                    result.get("net_result_divine"),
                    request_json,
                    result_json,
                ),
            )
            row = connection.execute(
                "SELECT * FROM farm_research_runs WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return self._farm_research_run_dict(row)

    def update_farm_research_run(
        self, run_id: int, request: dict[str, object], result: dict[str, object]
    ) -> dict[str, object] | None:
        request_json = json.dumps(request, ensure_ascii=False, sort_keys=True, allow_nan=False)
        result_json = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE farm_research_runs
                SET activity_name = ?, league = ?, runs_completed = ?,
                    net_result_divine = ?, request_json = ?, result_json = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    str(request["activity_name"]),
                    str(request["league"]),
                    int(request["runs_completed"]),
                    result.get("net_result_divine"),
                    request_json,
                    result_json,
                    run_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM farm_research_runs WHERE id = ?", (run_id,)
            ).fetchone()
        return self._farm_research_run_dict(row)

    def delete_farm_research_run(self, run_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM farm_research_runs WHERE id = ?", (run_id,))
            return cursor.rowcount > 0

    def list_crafting_recipes(self) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, name, request_json, created_at, updated_at "
                "FROM crafting_recipes ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "name": str(row["name"]),
                "request": json.loads(row["request_json"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def save_crafting_recipe(self, name: str, request: dict[str, object]) -> dict[str, object]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Recipe name is required.")
        if len(clean_name) > 80:
            raise ValueError("Recipe name must be 80 characters or fewer.")
        serialized = json.dumps(request, ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO crafting_recipes (name, request_json)
                VALUES (?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    request_json = excluded.request_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (clean_name, serialized),
            )
            row = connection.execute(
                "SELECT id, name, request_json, created_at, updated_at "
                "FROM crafting_recipes WHERE name = ? COLLATE NOCASE",
                (clean_name,),
            ).fetchone()
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "request": json.loads(row["request_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def delete_crafting_recipe(self, recipe_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM crafting_recipes WHERE id = ?", (recipe_id,))
            return cursor.rowcount > 0

    def get_paper_risk_settings(self) -> dict[str, object]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT preset, reserve_mode, reserve_value, max_position_divine, "
                "max_invested_divine, max_loss_per_position_divine, max_open_positions, "
                "updated_at FROM paper_risk_settings WHERE id = 1"
            ).fetchone()
        if row is None:
            return {
                "preset": "balanced",
                "reserve_mode": "amount",
                "reserve_value": 25.0,
                "max_position_divine": 15.0,
                "max_invested_divine": 75.0,
                "max_loss_per_position_divine": 3.0,
                "max_open_positions": 8,
                "updated_at": None,
            }
        return {
            "preset": str(row["preset"]),
            "reserve_mode": str(row["reserve_mode"]),
            "reserve_value": float(row["reserve_value"]),
            "max_position_divine": float(row["max_position_divine"]),
            "max_invested_divine": float(row["max_invested_divine"]),
            "max_loss_per_position_divine": float(row["max_loss_per_position_divine"]),
            "max_open_positions": int(row["max_open_positions"]),
            "updated_at": row["updated_at"],
        }

    def save_paper_risk_settings(
        self,
        *,
        preset: str,
        reserve_mode: str,
        reserve_value: float,
        max_position_divine: float,
        max_invested_divine: float,
        max_loss_per_position_divine: float,
        max_open_positions: int,
    ) -> dict[str, object]:
        if preset not in {"balanced", "aggressive", "custom"}:
            raise ValueError("Risk preset must be Balanced, Aggressive or Custom.")
        if reserve_mode not in {"amount", "percent"}:
            raise ValueError("Reserve mode must be amount or percent.")
        numeric_limits = (
            reserve_value,
            max_position_divine,
            max_invested_divine,
            max_loss_per_position_divine,
        )
        if not all(math.isfinite(float(value)) for value in numeric_limits):
            raise ValueError("Risk settings must contain finite numeric values.")
        if reserve_value < 0 or (reserve_mode == "percent" and reserve_value > 100):
            raise ValueError("Reserve must be non-negative and a percentage cannot exceed 100.")
        if min(max_position_divine, max_invested_divine) <= 0:
            raise ValueError("Position and invested limits must be greater than zero.")
        if max_position_divine > max_invested_divine:
            raise ValueError("Maximum position cannot exceed maximum invested capital.")
        if max_loss_per_position_divine < 0 or max_open_positions < 1:
            raise ValueError("Loss warning must be non-negative and at least one position allowed.")
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO paper_risk_settings (
                    id, preset, reserve_mode, reserve_value, max_position_divine,
                    max_invested_divine, max_loss_per_position_divine,
                    max_open_positions, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    preset = excluded.preset,
                    reserve_mode = excluded.reserve_mode,
                    reserve_value = excluded.reserve_value,
                    max_position_divine = excluded.max_position_divine,
                    max_invested_divine = excluded.max_invested_divine,
                    max_loss_per_position_divine = excluded.max_loss_per_position_divine,
                    max_open_positions = excluded.max_open_positions,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    preset,
                    reserve_mode,
                    reserve_value,
                    max_position_divine,
                    max_invested_divine,
                    max_loss_per_position_divine,
                    max_open_positions,
                ),
            )
        return self.get_paper_risk_settings()

    def initialize_paper_wallet(self) -> dict[str, object]:
        """Seed the independent paper wallet once from the manually entered stash."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT id FROM paper_wallet WHERE id = 1").fetchone()
            if existing is None:
                profile = connection.execute(
                    "SELECT divine_orbs, exalted_orbs, chaos_orbs, configured "
                    "FROM player_profile WHERE id = 1"
                ).fetchone()
                if profile is None or not profile["configured"]:
                    raise ValueError(
                        "Set your real currency stash before initializing paper trading."
                    )
                connection.execute(
                    """
                    INSERT INTO paper_wallet (
                        id, initial_divine, initial_exalted, initial_chaos,
                        divine_balance, exalted_balance, chaos_balance
                    ) VALUES (1, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile["divine_orbs"],
                        profile["exalted_orbs"],
                        profile["chaos_orbs"],
                        profile["divine_orbs"],
                        profile["exalted_orbs"],
                        profile["chaos_orbs"],
                    ),
                )
        return self.get_paper_wallet()

    def get_paper_wallet(self) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM paper_wallet WHERE id = 1").fetchone()
        if row is None:
            return None
        return dict(row)

    def paper_transactions(self, limit: int = 100) -> list[dict[str, object]]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM paper_transactions ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def get_currency_rate_evidence(
        self,
        max_age_hours: float = 24.0,
        *,
        league: str | None = None,
        required_currencies: list[str] | None = None,
    ) -> dict[str, dict[str, object]]:
        """Return FX evidence from one provider and one price basis, never a mixed basket."""
        if not math.isfinite(max_age_hours) or max_age_hours <= 0:
            raise ValueError("max_age_hours must be finite and greater than zero.")
        now = datetime.now(UTC)
        cutoff = now - timedelta(hours=max_age_hours)
        aliases = {
            "divine": "divine",
            "divine orb": "divine",
            "divine orbs": "divine",
            "exalted": "exalted",
            "exalted orb": "exalted",
            "exalted orbs": "exalted",
            "chaos": "chaos",
            "chaos orb": "chaos",
            "chaos orbs": "chaos",
        }
        required = {
            aliases[value.strip().casefold()]
            for value in (required_currencies or [])
            if value.strip().casefold() in aliases
        } - {"divine"}
        with self._connect() as connection:
            query = "SELECT payload FROM market_observations WHERE category = 'currency'"
            params: tuple[str, ...] = ()
            if league:
                query += " AND league = ? COLLATE NOCASE"
                params = (league,)
            query += " ORDER BY observed_at DESC, id DESC"
            rows = connection.execute(query, params).fetchall()

        grouped: dict[tuple[str, str], dict[str, dict[str, object]]] = {}
        for row in rows:
            observation = MarketObservation.model_validate_json(row["payload"])
            key = aliases.get(observation.item_name.strip().casefold())
            observed_at = observation.observed_at
            if observed_at.tzinfo is None:
                observed_at = observed_at.replace(tzinfo=UTC)
            observed_at = observed_at.astimezone(UTC)
            quote_currency = observation.price_currency.strip().casefold()
            if (
                key is None
                or key == "divine"
                or observed_at < cutoff
                or observed_at > now + timedelta(minutes=5)
                or observation.price_kind not in {PriceKind.LISTING, PriceKind.COMPLETED_TRADE}
                or quote_currency not in {"divine", "divine orb", "divine-orb"}
                or not math.isfinite(observation.price_amount)
                or observation.price_amount <= 0
            ):
                continue
            group_key = (observation.source.casefold(), observation.price_kind.value)
            group = grouped.setdefault(group_key, {})
            if key not in group:
                age_hours = max(0.0, (now - observed_at).total_seconds() / 3600.0)
                group[key] = {
                    "rate": float(observation.price_amount),
                    "source": observation.source,
                    "price_kind": observation.price_kind.value,
                    "observed_at": observation.observed_at.isoformat(),
                    "age_hours": round(age_hours, 3),
                    "league": observation.league,
                    "quote_currency": observation.price_currency,
                }

        if required:
            ranked = sorted(
                grouped.values(),
                key=lambda group: (
                    len(required.intersection(group)),
                    min(
                        (
                            datetime.fromisoformat(str(group[key]["observed_at"])).timestamp()
                            for key in required.intersection(group)
                        ),
                        default=0.0,
                    ),
                    max(
                        (
                            datetime.fromisoformat(str(value["observed_at"])).timestamp()
                            for value in group.values()
                        ),
                        default=0.0,
                    ),
                ),
                reverse=True,
            )
        else:
            ranked = sorted(
                grouped.values(),
                key=lambda group: (
                    len(group),
                    min(
                        (
                            datetime.fromisoformat(str(value["observed_at"])).timestamp()
                            for value in group.values()
                        ),
                        default=0.0,
                    ),
                ),
                reverse=True,
            )
        selected = ranked[0] if ranked else {}
        evidence: dict[str, dict[str, object]] = {
            "divine": {
                "rate": 1.0,
                "source": "identity",
                "price_kind": "identity",
                "observed_at": None,
                "age_hours": 0.0,
                "league": league or "",
                "quote_currency": "Divine",
            }
        }
        evidence.update(selected)
        return evidence

    def get_currency_rates(
        self,
        max_age_hours: float = 24.0,
        *,
        league: str | None = None,
        required_currencies: list[str] | None = None,
    ) -> dict[str, float]:
        """Return Divine rates from one source and one price basis."""
        evidence = self.get_currency_rate_evidence(
            max_age_hours, league=league, required_currencies=required_currencies
        )
        return {key: float(value["rate"]) for key, value in evidence.items()}

    def execute_paper_trade(
        self,
        *,
        action: str,
        item_name: str,
        quantity: float,
        unit_price: float,
        price_currency: str,
        rates: dict[str, float],
        rate_evidence: dict[str, dict[str, object]] | None = None,
    ) -> dict[str, object]:
        """Book a simulated buy/sell atomically; risk limits use Divine equivalents."""
        currency = price_currency.strip().casefold()
        currency_keys = {
            "divine": "divine",
            "divine orb": "divine",
            "exalted": "exalted",
            "exalted orb": "exalted",
            "chaos": "chaos",
            "chaos orb": "chaos",
        }
        currency_key = currency_keys.get(currency)
        if currency_key is None:
            raise ValueError("Currency must be Divine, Exalted or Chaos.")
        if action not in {"buy", "sell"}:
            raise ValueError("Action must be buy or sell.")
        if (
            not item_name.strip()
            or not math.isfinite(quantity)
            or not math.isfinite(unit_price)
            or quantity <= 0
            or unit_price <= 0
        ):
            raise ValueError("Item, quantity and unit price must be finite and positive.")
        # Every supplied rate can participate in reserve valuation below, even
        # when the trade itself is denominated in another currency.
        for rate_key, rate_value in rates.items():
            if (
                not isinstance(rate_value, (int, float))
                or not math.isfinite(rate_value)
                or rate_value <= 0
            ):
                raise ValueError(f"Exchange rate for {rate_key} must be finite and positive.")
        divine_rate = rates.get(currency_key)
        if divine_rate is None:
            raise ValueError(
                f"No valid current Divine exchange rate is available for {currency_key.title()}."
            )
        total_currency = quantity * unit_price
        total_divine = total_currency * divine_rate
        if not math.isfinite(total_currency) or not math.isfinite(total_divine):
            raise ValueError("Trade value must be finite.")
        balance_columns = {
            "divine": "divine_balance",
            "exalted": "exalted_balance",
            "chaos": "chaos_balance",
        }
        balance_column = balance_columns[currency_key]

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            wallet = connection.execute("SELECT * FROM paper_wallet WHERE id = 1").fetchone()
            if wallet is None:
                raise ValueError("Initialize the paper wallet from your stash first.")
            risk_row = connection.execute(
                "SELECT reserve_mode, reserve_value, max_position_divine, "
                "max_invested_divine, max_open_positions FROM paper_risk_settings WHERE id = 1"
            ).fetchone()
            risk = (
                dict(risk_row)
                if risk_row is not None
                else {
                    "reserve_mode": "amount",
                    "reserve_value": 25.0,
                    "max_position_divine": 15.0,
                    "max_invested_divine": 75.0,
                    "max_open_positions": 8,
                }
            )
            transactions = connection.execute(
                "SELECT action, item_name, quantity, total_divine "
                "FROM paper_transactions ORDER BY id"
            ).fetchall()
            positions: dict[str, dict[str, float]] = {}
            for row in transactions:
                key = str(row["item_name"]).casefold()
                position = positions.setdefault(key, {"quantity": 0.0, "cost": 0.0})
                qty = float(row["quantity"])
                value = float(row["total_divine"])
                if row["action"] == "buy":
                    position["quantity"] += qty
                    position["cost"] += value
                elif position["quantity"] > 0:
                    sold = min(qty, position["quantity"])
                    average_cost = position["cost"] / position["quantity"]
                    position["quantity"] -= sold
                    position["cost"] -= average_cost * sold

            position = positions.get(item_name.strip().casefold(), {"quantity": 0.0, "cost": 0.0})
            held_quantity = position["quantity"]
            cost_basis = position["cost"]
            deployed = sum(
                value["cost"] for value in positions.values() if value["quantity"] > 1e-9
            )
            open_positions = sum(1 for value in positions.values() if value["quantity"] > 1e-9)
            realized = None

            if action == "buy":
                balance = float(wallet[balance_column])
                if balance + 1e-9 < total_currency:
                    raise ValueError(f"Not enough {currency_key.title()} Orbs in the paper wallet.")
                if cost_basis + total_divine > float(risk["max_position_divine"]) + 1e-9:
                    raise ValueError(
                        "Position limit exceeded: maximum "
                        f"{float(risk['max_position_divine']):g} DIV per item."
                    )
                if deployed + total_divine > float(risk["max_invested_divine"]) + 1e-9:
                    raise ValueError(
                        "Portfolio allocation limit exceeded: maximum "
                        f"{float(risk['max_invested_divine']):g} DIV invested."
                    )
                if held_quantity <= 1e-9 and open_positions >= int(risk["max_open_positions"]):
                    raise ValueError(
                        "Position limit exceeded: maximum "
                        f"{int(risk['max_open_positions'])} open positions."
                    )
                unpriced_balances = [
                    currency_name
                    for currency_name, balance_key in (
                        ("Exalted", "exalted_balance"),
                        ("Chaos", "chaos_balance"),
                    )
                    if float(wallet[balance_key]) > 0
                    and rates.get(currency_name.casefold()) is None
                ]
                if unpriced_balances:
                    raise ValueError(
                        "Cannot verify the 25 DIV reserve until an observed exchange "
                        f"rate is available for {', '.join(unpriced_balances)}."
                    )
                liquid_value = (
                    float(wallet["divine_balance"])
                    + float(wallet["exalted_balance"]) * rates.get("exalted", 0.0)
                    + float(wallet["chaos_balance"]) * rates.get("chaos", 0.0)
                )
                portfolio_value_at_cost = liquid_value + deployed
                required_reserve = (
                    float(risk["reserve_value"])
                    if risk["reserve_mode"] == "amount"
                    else portfolio_value_at_cost * float(risk["reserve_value"]) / 100.0
                )
                liquid_after = liquid_value - total_divine
                if liquid_after < required_reserve - 1e-9:
                    reserve_label = (
                        f"{required_reserve:g} DIV"
                        if risk["reserve_mode"] == "amount"
                        else f"{float(risk['reserve_value']):g}% of wallet value"
                    )
                    raise ValueError(
                        f"Protected reserve: keep at least {reserve_label} uninvested."
                    )
                connection.execute(
                    f"UPDATE paper_wallet SET {balance_column} = {balance_column} - ? WHERE id = 1",
                    (total_currency,),
                )
            else:
                if held_quantity + 1e-9 < quantity:
                    raise ValueError(f"Cannot sell {quantity:g}; only {held_quantity:g} held.")
                average_cost = cost_basis / held_quantity if held_quantity else 0.0
                realized = total_divine - average_cost * quantity
                connection.execute(
                    f"UPDATE paper_wallet SET {balance_column} = {balance_column} + ? WHERE id = 1",
                    (total_currency,),
                )

            cursor = connection.execute(
                """
                INSERT INTO paper_transactions (
                    action, item_name, quantity, unit_price, price_currency,
                    divine_rate, total_divine, realized_pnl_divine,
                    fx_source, fx_price_kind, fx_observed_at, fx_league
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    action,
                    item_name.strip(),
                    quantity,
                    unit_price,
                    currency_key.title(),
                    divine_rate,
                    total_divine,
                    realized,
                    str(
                        (rate_evidence or {}).get(currency_key, {}).get("source", "legacy/unknown")
                    ),
                    str((rate_evidence or {}).get(currency_key, {}).get("price_kind", "unknown")),
                    (rate_evidence or {}).get(currency_key, {}).get("observed_at"),
                    str((rate_evidence or {}).get(currency_key, {}).get("league", "")),
                ),
            )
            transaction_id = int(cursor.lastrowid)

        return {
            "id": transaction_id,
            "action": action,
            "item_name": item_name.strip(),
            "quantity": quantity,
            "total_divine": total_divine,
            "realized_pnl_divine": realized,
            "wallet": self.get_paper_wallet(),
        }

    def paper_realized_pnl(self) -> float:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(realized_pnl_divine), 0) AS total FROM paper_transactions"
            ).fetchone()
        return float(row["total"])

    def paper_positions(self) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM paper_transactions ORDER BY id").fetchall()
        positions: dict[str, dict[str, object]] = {}
        for trade in rows:
            name = str(trade["item_name"])
            key = name.casefold()
            position = positions.setdefault(
                key, {"item_name": name, "quantity": 0.0, "cost_divine": 0.0}
            )
            qty = float(trade["quantity"])
            value = float(trade["total_divine"])
            if trade["action"] == "buy":
                position["quantity"] = float(position["quantity"]) + qty
                position["cost_divine"] = float(position["cost_divine"]) + value
            else:
                held = float(position["quantity"])
                if held > 0:
                    sold = min(qty, held)
                    average = float(position["cost_divine"]) / held
                    position["quantity"] = held - sold
                    position["cost_divine"] = float(position["cost_divine"]) - average * sold
        return [
            {
                **value,
                "average_cost_divine": (
                    float(value["cost_divine"]) / float(value["quantity"])
                    if float(value["quantity"]) > 0
                    else 0.0
                ),
            }
            for value in positions.values()
            if float(value["quantity"]) > 1e-9
        ]

    def data_retention_report(self, older_than_days: int = 90) -> dict[str, object]:
        """Report database volume and old-observation candidates without deleting data."""
        if not isinstance(older_than_days, int) or isinstance(older_than_days, bool):
            raise TypeError("Retention age must be a whole number of days.")
        if not 1 <= older_than_days <= 3650:
            raise ValueError("Retention age must be between 1 and 3650 days.")
        cutoff = (datetime.now(UTC) - timedelta(days=older_than_days)).isoformat()
        table_specs = {
            "market_observations": ("observed_at", True),
            "mod_combo_observations": ("observed_at", True),
            "price_alerts": ("created_at", False),
            "price_alert_events": ("created_at", False),
            "farm_research_runs": ("created_at", False),
            "paper_transactions": ("created_at", False),
            "mod_research_queue": ("updated_at", False),
            "crafting_recipes": ("updated_at", False),
        }
        tables: dict[str, dict[str, object]] = {}
        with self._connect() as connection:
            for table, (time_column, retention_candidate) in table_specs.items():
                row = connection.execute(
                    f"SELECT COUNT(*) AS total, MIN({time_column}) AS oldest, "
                    f"MAX({time_column}) AS newest FROM {table}"
                ).fetchone()
                old_count = 0
                if retention_candidate:
                    old_row = connection.execute(
                        f"SELECT COUNT(*) AS total FROM {table} WHERE {time_column} < ?",
                        (cutoff,),
                    ).fetchone()
                    old_count = int(old_row["total"])
                tables[table] = {
                    "rows": int(row["total"]),
                    "oldest": row["oldest"],
                    "newest": row["newest"],
                    "older_than_cutoff": old_count,
                    "retention_candidate": retention_candidate,
                }
        with self._connect() as connection:
            referenced_old_market = int(
                connection.execute(
                    """
                    SELECT COUNT(DISTINCT market.id)
                    FROM market_observations AS market
                    INNER JOIN price_alert_events AS events
                        ON events.observation_id = market.id
                    WHERE market.observed_at < ?
                    """,
                    (cutoff,),
                ).fetchone()[0]
            )
        old_market = int(tables["market_observations"]["older_than_cutoff"])
        tables["market_observations"]["referenced_by_alert_events"] = referenced_old_market
        tables["market_observations"]["eligible_after_reference_check"] = max(
            0, old_market - referenced_old_market
        )
        tables["mod_combo_observations"]["cleanup_policy"] = (
            "Protected: historical Mod Intelligence valuation evidence is retained."
        )
        return {
            "retention_days": older_than_days,
            "cutoff": cutoff,
            "total_rows": sum(int(value["rows"]) for value in tables.values()),
            "tables": tables,
            "cleanup_safety": {
                "old_market_observations": old_market,
                "referenced_by_alert_events": referenced_old_market,
                "eligible_market_observations": max(0, old_market - referenced_old_market),
                "mod_combo_observations_policy": "protected",
            },
            "deletion_performed": False,
            "policy": (
                "Read-only preview. Alert-referenced market observations and all Mod Intelligence "
                "observations are protected; no records are deleted automatically."
            ),
        }

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM market_observations").fetchone()
        return int(row["total"])
