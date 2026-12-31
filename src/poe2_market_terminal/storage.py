"""SQLite persistence for market snapshots and mod-combination observations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .market import MarketObservation
from .mod_valuation import ModComboObservation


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
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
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

    def add_mod_observation(self, observation: ModComboObservation) -> int:
        payload = observation.model_dump_json()
        with self._connect() as connection:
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
            return int(cursor.lastrowid)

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


    def initialize_paper_wallet(self) -> dict[str, object]:
        """Seed the independent paper wallet once from the manually entered stash."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT id FROM paper_wallet WHERE id = 1"
            ).fetchone()
            if existing is None:
                profile = connection.execute(
                    "SELECT divine_orbs, exalted_orbs, chaos_orbs, configured "
                    "FROM player_profile WHERE id = 1"
                ).fetchone()
                if profile is None or not profile["configured"]:
                    raise ValueError("Set your real currency stash before initializing paper trading.")
                connection.execute(
                    """
                    INSERT INTO paper_wallet (
                        id, initial_divine, initial_exalted, initial_chaos,
                        divine_balance, exalted_balance, chaos_balance
                    ) VALUES (1, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile["divine_orbs"], profile["exalted_orbs"], profile["chaos_orbs"],
                        profile["divine_orbs"], profile["exalted_orbs"], profile["chaos_orbs"],
                    ),
                )
        return self.get_paper_wallet()

    def get_paper_wallet(self) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM paper_wallet WHERE id = 1"
            ).fetchone()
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

    def execute_paper_trade(
        self,
        *,
        action: str,
        item_name: str,
        quantity: float,
        unit_price: float,
        price_currency: str,
        divine_rate: float,
    ) -> dict[str, object]:
        """Book a simulated buy/sell atomically; all risk limits use Divine equivalents."""
        currency = price_currency.strip().casefold()
        currency_columns = {
            "divine": ("divine_balance", "Divine Orb"),
            "divine orb": ("divine_balance", "Divine Orb"),
            "exalted": ("exalted_balance", "Exalted Orb"),
            "exalted orb": ("exalted_balance", "Exalted Orb"),
            "chaos": ("chaos_balance", "Chaos Orb"),
            "chaos orb": ("chaos_balance", "Chaos Orb"),
        }
        if currency not in currency_columns:
            raise ValueError("Currency must be Divine, Exalted or Chaos.")
        balance_column, canonical_currency = currency_columns[currency]
        if action not in {"buy", "sell"}:
            raise ValueError("Action must be buy or sell.")
        if not item_name.strip() or quantity <= 0 or unit_price <= 0 or divine_rate <= 0:
            raise ValueError("Item, quantity, price and Divine conversion rate must be positive.")
        total_currency = quantity * unit_price
        total_divine = total_currency * divine_rate

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            wallet = connection.execute(
                "SELECT * FROM paper_wallet WHERE id = 1"
            ).fetchone()
            if wallet is None:
                raise ValueError("Initialize the paper wallet from your stash first.")
            transactions = connection.execute(
                "SELECT action, item_name, quantity, total_divine "
                "FROM paper_transactions ORDER BY id"
            ).fetchall()
            held_quantity = 0.0
            cost_basis = 0.0
            open_items: dict[str, float] = {}
            deployed = 0.0
            for row in transactions:
                name = str(row["item_name"]).casefold()
                qty = float(row["quantity"])
                value = float(row["total_divine"])
                if row["action"] == "buy":
                    open_items[name] = open_items.get(name, 0.0) + qty
                    deployed += value
                else:
                    previous_qty = open_items.get(name, 0.0)
                    if previous_qty > 0:
                        allocated_cost = deployed * 0.0
                        del allocated_cost
                        open_items[name] = max(0.0, previous_qty - qty)
            # Rebuild remaining average cost basis per item from the ledger.
            positions: dict[str, dict[str, float]] = {}
            for row in transactions:
                name = str(row["item_name"]).casefold()
                position = positions.setdefault(name, {"quantity": 0.0, "cost": 0.0})
                qty = float(row["quantity"])
                value = float(row["total_divine"])
                if row["action"] == "buy":
                    position["quantity"] += qty
                    position["cost"] += value
                elif position["quantity"] > 0:
                    sold = min(qty, position["quantity"])
                    average = position["cost"] / position["quantity"]
                    position["quantity"] -= sold
                    position["cost"] -= average * sold
            position = positions.get(item_name.strip().casefold(), {"quantity": 0.0, "cost": 0.0})
            held_quantity = position["quantity"]
            cost_basis = position["cost"]
            open_positions = sum(1 for value in positions.values() if value["quantity"] > 1e-9)
            if action == "buy":
                balance = float(wallet[balance_column])
                if balance + 1e-9 < total_currency:
                    raise ValueError(f"Not enough {canonical_currency} in the paper wallet.")
                if cost_basis + total_divine > 15.0 + 1e-9:
                    raise ValueError("Position limit exceeded: maximum 15 DIV per item.")
                if deployed + total_divine > 75.0 + 1e-9:
                    raise ValueError("Portfolio allocation limit exceeded: maximum 75 DIV invested.")
                if item_name.strip().casefold() not in positions and open_positions >= 8:
                    raise ValueError("Position limit exceeded: maximum 8 open positions.")
                liquid_after = (
                    float(wallet["divine_balance"])
                    + float(wallet["exalted_balance"]) * 0.0
                    + float(wallet["chaos_balance"]) * 0.0
                )
                if balance_column == "divine_balance":
                    liquid_after -= total_currency
                if liquid_after < 25.0 and balance_column == "divine_balance":
                    raise ValueError("Protected reserve: keep at least 25 DIV uninvested.")
                connection.execute(
                    f"UPDATE paper_wallet SET {balance_column} = {balance_column} - ? WHERE id = 1",
                    (total_currency,),
                )
                realized = None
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
                    divine_rate, total_divine, realized_pnl_divine
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    action, item_name.strip(), quantity, unit_price, canonical_currency,
                    divine_rate, total_divine, realized,
                ),
            )
            transaction_id = int(cursor.lastrowid)
        return {"id": transaction_id, "action": action, "item_name": item_name.strip(),
                "quantity": quantity, "total_divine": total_divine,
                "realized_pnl_divine": realized, "wallet": self.get_paper_wallet()}

    def paper_positions(self) -> list[dict[str, object]]:
        transactions = self.paper_transactions(limit=1000)
        positions: dict[str, dict[str, object]] = {}
        for trade in reversed(transactions):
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
            {**value, "average_cost_divine": (
                float(value["cost_divine"]) / float(value["quantity"])
                if float(value["quantity"]) > 0 else 0.0
            )}
            for value in positions.values() if float(value["quantity"]) > 1e-9
        ]

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM market_observations").fetchone()
        return int(row["total"])
