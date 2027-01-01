# Test Coverage Audit — PoE 2 Market Terminal

Last audited: 2027-01-01  
Branch: `main`  
Audit baseline commit: `cc34baa18d429da4b0fdd1acf3ee9a8083795e68`

This is a working inventory, not a claim that every behavior is fully tested. A listed test file proves only that a test area exists; its assertions and interaction coverage must still be reviewed. Items marked as gaps remain open until verified.

## Latest verified quality baseline

- Latest verified quality/release run **#497**, commit `cc34baa18d429da4b0fdd1acf3ee9a8083795e68`: **195 Python tests passed**.
- Total measured Python coverage: **85%**. The workflow reports the aggregate percentage; detailed statement/branch counts from earlier runs are not carried forward as current counts.
- `alerts.py`: **100%** coverage; `poe_ninja.py`: **86%**; `worker.py`: **84%** (per-module figures remain from the detailed module report; run #488 confirms the overall total).
- Frontend utility behavior tests, including complete vs partial sync-result summaries, passed; the workflow does not currently publish a separate Node test count.
- Ruff check/format, frontend utility behavior and syntax, `pip-audit` (no known vulnerabilities), Python distributions and metadata validation passed in #497.
- Run #486 verified the worker → SQLite → scanner → Mod Intelligence → Market Regime API integration, selected-league filtering for Scanner and Mod Intelligence, and release-detector behavior across the unreleased diff since the latest stable tag.
- Windows native build, portable/installer assembly, package smoke and release publication all passed in run #497. Both v0.1.45 assets were published after smoke tests.
- Latest published release is **v0.1.45** ([GitHub release](https://github.com/OPuder/PoE-2-Market-Terminal/releases/tag/v0.1.45)), with portable ZIP and installer EXE. Portable SHA-256: `ef4dcd9c95d2ef1d2e5989d33dee659b91faf65d92aebe764c60ae05f0b99fd1`; installer SHA-256: `842f77ddf7774738a4221172abce4b97628af619af3862aa1308d0db659ab8bb`. These CI checks do not prove interactive GUI startup, real PoE clipboard behavior or live provider availability.

## Backend modules and test mapping

| Production area | Test coverage / current assessment |
|---|---|
| Market models | `test_market.py`; continue reviewing normalization, invalid values and identity boundaries. |
| Item text parser | `test_item_import.py`; representative game clipboard fixtures and malformed variants remain important. |
| Price preparation / manual listing | `test_price_check.py`; API path covered, but full game-to-URL acceptance remains open. |
| Global hotkey companion | `test_ingame_companion.py`; shortcut normalization, Win32 key mapping, URL handoff, unsupported platform, successful registration/event/open/unregister, conflicts, pointer-sized Unicode clipboard handles and clipboard-open failure are covered. Real PoE/Windows acceptance remains open. |
| Settings and hotkey persistence | `test_settings.py`; cross-screen propagation and restart/API integration remain open. |
| Scanner | `test_scanner.py`, `test_scanner_api.py`; add source/league/price-kind isolation and portfolio/alerts consumer interactions. |
| Price alerts | `test_price_alerts.py`; storage lifecycle, deduplication/rearming, modifier filters, matcher branches and worker-to-alert interaction are covered. `alerts.py` reached 100% in run #433. Frontend notification/audio acceptance remains open. |
| Paper trading / portfolio | `test_paper_trading.py`, `test_paper_api.py`; FX unknown/stale data, risk-settings interaction and restart/ledger scenarios remain open. |
| SQLite storage | `test_storage.py`, `test_mod_storage.py`, `test_database_backup_api.py`; schema versioning, refusal of newer unsupported schemas, historical v0.1.6 migration, broad data preservation, backup/restore round-trip, invalid-backup safety and automatic pre-restore safety copy are covered. Other intermediate historical schemas and live user-machine recovery remain open. |
| Background worker | `test_worker.py`; lifecycle/restart, overlap protection, league selection, recovery/backoff, rate-limit cooldown and worker-to-alert integration are covered. Coverage: 84%. New API tests verify partial-sync category errors, worker status propagation, provider HTTP 500 mapping and `Retry-After` preservation. Partial persistence failure and loop-stop behavior remain open. |
| poe.ninja client | `test_poe_ninja.py`; HTTP cache/304, 429, network/JSON failures, league parsing and all supported collection categories are covered. Coverage: 86%. More provider edge cases remain open. |
| Currency Pulse | `test_currency_pulse.py`, `test_currency_pulse_api.py`; cross-workspace integration with exchange matrix/opportunity display remains open. |
| Exchange Matrix | `test_exchange_matrix.py`, `test_exchange_matrix_api.py`; currency quote/league/source cross-feature regression remains open. |
| Market Regime | `test_market_regime.py`, `test_market_regime_api.py`; workflow #476 verifies worker snapshots persist and feed the Market Regime API alongside scanner and Mod Intelligence. Other source/league/quote-currency and long-history scenarios remain open. |
| Mod Intelligence | `test_mod_valuation.py`, `test_mod_api.py`, `test_mod_storage.py`; parser → exact combo → persisted observation → UI/API integration remains open. |
| Crafting EV | `test_crafting_ev.py`; API contract, saved-strategy persistence and market-value input interaction remain open. |
| Research queue | `test_research_queue.py`; worker/queue/storage lifecycle and restart recovery remain open. |
| Native desktop shell | `test_desktop_app.py`; successful startup/shutdown, occupied port, failed health readiness, missing WebView and WebView startup failure are covered. Real Windows desktop session remains open. |
| Launcher / updater | `test_launcher.py`; version/no-update, release download, SHA-256 mismatch, safe extraction, missing executable, rollback, fallback launch and readable error messages are covered. Packaged in-place update acceptance remains open. |
| Frontend | `test_ui.py` plus Node utility behavior tests; complete/partial sync summaries and category-level error details are covered. Navigation, full rendered loading/error states, clipboard handoff and broader API-failure interactions remain open. |
| Windows installer / portable | `.github/workflows/ci.yml`; run #497 built both packages, smoke-tested portable and installer packages, and successfully published v0.1.45. Real interactive startup, installed in-place update and user-data preservation on the user's PC remain open. |

## Work completed in this audit pass

## Latest verified increments — workflow #497

- Worker snapshot → SQLite → scanner → Mod Intelligence → Market Regime API is covered by `test_worker_snapshot_flows_into_scanner_and_mod_intelligence_api`; run #476 passed the complete quality gate.
- Release selection is covered by `tests/test_release_detection.py`: application/installer inputs trigger a release, while docs/tests/CI-only changes do not; the GitHub Actions output newline is tested. Run #476 logged no application files and skipped Windows packaging.
- `test_store_reopen_preserves_trading_settings_history_and_research` closes and reopens the SQLite database and verifies persisted player stash, settings/hotkey state, risk settings, paper wallet and ledger, alert/event, market/mod history, research queue and crafting recipe. Run #486 passed this test. `test_store_migrates_legacy_alerts_and_preserves_existing_events` verifies that upgrading a legacy alert schema preserves existing alert-event rows, defaults new modifier fields, and retains read/unread behavior after reopening; workflow #488 passed.
- Current verified suite: **195 Python tests, 85% coverage** (run #497).

- Added API/UI regression coverage for partial poe.ninja sync results: category errors survive the sync endpoint and worker-status response, provider HTTP 500 maps to a gateway error, `Retry-After` survives rate limiting, and the frontend distinguishes partial from complete syncs. Workflow #465 verified these additions.

- Added API/UI regression coverage for partial poe.ninja sync results: category errors survive the sync endpoint and worker-status response, provider HTTP 500 maps to a gateway error, `Retry-After` survives rate limiting, and the frontend distinguishes partial from complete syncs.
- Workflow #465 verified the expanded suite and published release `v0.1.41`.

- Added dedicated hotkey and clipboard regression tests and corrected the 64-bit Win32 clipboard handle signatures.
- Added native desktop startup/shutdown tests and expanded updater download/integrity/rollback tests.
- Corrected launcher error strings to use real line breaks.
- Added direct alert matcher tests, worker lifecycle/cross-feature tests, poe.ninja HTTP/client tests and a legacy SQLite alert migration test.
- Added Windows CI smoke automation for the portable archive and installer, including a sentinel that must survive uninstall.
- Release `v0.1.34` was published from commit `34a8e85a8dba8afccc5f4f17977c8c9f1c671618`. It includes the pointer-safe clipboard fix, but predates the later desktop/updater/coverage additions.


- Workflow #497 added schema versioning (PRAGMA user_version), migration on open, refusal to open a database from a newer unsupported schema, and backup/restore support. Tests include a real historical v0.1.6 schema fixture, preservation of profile/settings/wallet/ledger/market/mod data, creation of newer tables/defaults, backup/restore round-trip, invalid backup rejection without data loss, API backup download/restore, and safety-copy creation before replacement.
- Workflow #497 passed the full quality gate and Windows release pipeline: 195 Python tests, 85% coverage, Ruff/JS checks and dependency audit; native build, portable/installer assembly and package smoke tests passed. Release v0.1.45 was published with both required assets.

## Immediate priorities

1. **P0 — In-game Price Checker:** parser/API/hotkey/clipboard regression tests pass. Still required: actual PoE item copy on Windows and verification that the correct league and official trade search open.
3. **P0 — Windows app startup and updater:** desktop/launcher tests pass. Still required: real interactive startup and an in-place update with user data preserved.
4. **P1 — Feature interactions:** settings/league propagation; worker → storage → scanner/alerts/market regime/mod intelligence; paper wallet ↔ FX ↔ risk settings; saved crafting strategy ↔ exact mod valuation; sync partial-success API/UI propagation.
5. **P1 — Database upgrades:** create databases from supported prior schemas, migrate, reopen and verify user data/settings/ledger/history remain intact.
6. **P1 — Frontend behavior:** test actual user actions and API response states, not syntax alone.
7. **P2 — Final Windows acceptance:** installer and portable CI smoke plus interactive acceptance on a real user machine. Release publication is revalidated by #486; real interactive startup/update acceptance remains open.

## Rules for audit status

- A related test file does not prove complete coverage.
- Do not mark an area complete until assertions have been inspected and required tests pass.
- Manual game/UI checks remain explicitly open where CI cannot reproduce the actual game or desktop session.
- Update this document whenever the test inventory or coverage status changes.
