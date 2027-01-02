"""Compliant background refresh worker for supported poe.ninja economy snapshots."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from .config import Settings
from .poe_ninja import PoeNinjaClient, PoeNinjaRateLimitError
from .storage import MarketStore

logger = logging.getLogger(__name__)


class MarketBackgroundWorker:
    """Refresh supported aggregate feeds at a conservative cadence with backoff."""

    def __init__(
        self,
        store: MarketStore,
        settings: Settings,
        client_factory: Callable[[], PoeNinjaClient] = PoeNinjaClient,
    ) -> None:
        self.store = store
        self.settings = settings
        self.client_factory = client_factory
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._next_run = datetime.now(UTC)
        self._last_success: str | None = None
        self._last_error: str | None = None
        self._last_result: dict[str, object] | None = None
        self._consecutive_failures = 0
        self._state = "waiting"

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": True,
                "state": self._state,
                "interval_seconds": self.settings.refresh_seconds,
                "next_run_at": self._next_run.isoformat(),
                "last_success_at": self._last_success,
                "last_error": self._last_error,
                "consecutive_failures": self._consecutive_failures,
                "last_result": self._last_result,
                "scope": (
                    "Documented poe.ninja economy feeds only: supported exchange "
                    "categories, uniques and tablets."
                ),
                "trade_site_queries": "Not automated. Waystone and rare-mod searches require user action.",
            }

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="poe2-market-worker", daemon=True
        )
        self._thread.start()

    def stop(self, timeout: float | None = 3) -> bool:
        """Stop the background loop; pass None to wait until it has fully exited."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                return False
        with self._lock:
            self._state = "stopped"
        return True

    def run_once(self) -> dict[str, object]:
        """Run one supported snapshot collection without overlapping another sync."""
        if not self._run_lock.acquire(blocking=False):
            raise RuntimeError("A market refresh is already running.")
        try:
            return self._run_once()
        finally:
            self._run_lock.release()

    def _run_once(self) -> dict[str, object]:
        """Perform one serialized snapshot collection."""
        with self._lock:
            self._state = "syncing"
        try:
            client = self.client_factory()
            preferences = self.store.get_app_settings()
            league_selection = str(preferences["league_selection"])
            league = (
                self.settings.league
                if self.settings.league
                else client.current_league()
                if league_selection == "current"
                else league_selection
            )
            observations, combinations, category_counts = client.collect(league)
            market_added = 0
            market_duplicates = 0
            for observation in observations:
                _, inserted = self.store.add_observation_if_new(observation)
                market_added += int(inserted)
                market_duplicates += int(not inserted)
            mod_added = 0
            mod_duplicates = 0
            for combination in combinations:
                _, inserted = self.store.add_mod_observation_if_new(combination)
                mod_added += int(inserted)
                mod_duplicates += int(not inserted)
            category_errors = dict(getattr(client, "last_collection_errors", {}))
            research_queue_updates = self.store.refresh_research_tasks_from_observations(
                combinations,
                mark_missing_stale=not bool(category_errors),
            )
            price_kind_counts: dict[str, int] = {}
            for observation in observations:
                kind = observation.price_kind.value
                price_kind_counts[kind] = price_kind_counts.get(kind, 0) + 1
            result: dict[str, object] = {
                "source": "poe.ninja economy API",
                "league": league,
                "market_observations_added": market_added,
                "market_observations_duplicate": market_duplicates,
                "mod_combinations_added": mod_added,
                "mod_combinations_duplicate": mod_duplicates,
                "research_queue_updates": research_queue_updates,
                "price_kind_counts": price_kind_counts,
                "categories": category_counts,
                "category_errors": category_errors,
                "partial": bool(category_errors),
            }
            now = datetime.now(UTC)
            with self._lock:
                self._last_success = now.isoformat()
                self._last_error = (
                    f"Partial poe.ninja sync: {len(category_errors)} categories failed."
                    if category_errors
                    else None
                )
                self._last_result = result
                self._consecutive_failures = 0
                self._next_run = now + timedelta(seconds=self.settings.refresh_seconds)
                self._state = "partial" if category_errors else "idle"
            return result
        except PoeNinjaRateLimitError as exc:
            now = datetime.now(UTC)
            delay = max(exc.retry_after_seconds, self.settings.refresh_seconds)
            with self._lock:
                self._consecutive_failures += 1
                self._last_error = str(exc)
                self._next_run = now + timedelta(seconds=delay)
                self._state = "rate_limited"
            raise
        except Exception as exc:
            now = datetime.now(UTC)
            with self._lock:
                self._consecutive_failures += 1
                delay = min(
                    self.settings.refresh_seconds * (2 ** min(self._consecutive_failures, 5)),
                    6 * 60 * 60,
                )
                self._last_error = str(exc)
                self._next_run = now + timedelta(seconds=delay)
                self._state = "error"
            raise

    def _run_loop(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                due_at = self._next_run
            wait_seconds = max(0.0, (due_at - datetime.now(UTC)).total_seconds())
            if self._stop.wait(wait_seconds):
                break
            try:
                self.run_once()
            except Exception:
                # Keep the long-running worker alive after unexpected adapter/storage errors.
                logger.exception("Background market refresh failed")
                continue
        with self._lock:
            self._state = "stopped"
