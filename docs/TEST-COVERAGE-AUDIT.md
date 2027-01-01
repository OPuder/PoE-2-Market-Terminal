# Test Coverage Audit — PoE 2 Market Terminal

Last audited: 2027-01-01  
Branch: `main`  
Audit baseline commit: `1e9eb0908628f68964f7e0c477b3d77290309cb4`

This is a working inventory, not a claim that every behavior is fully tested. A listed test file proves only that a test area exists; its assertions and interaction coverage must still be reviewed. Items marked as gaps are the first audit targets.

## Existing backend modules and current test mapping

| Production area | Existing tests found | Initial assessment / next audit |
|---|---|---|
| Market models | `test_market.py` | Review normalization, invalid values and identity boundaries |
| Item text parser | `test_item_import.py` | Add representative real clipboard fixtures and malformed variants |
| Price preparation / manual listing | `test_price_check.py` | Existing API path covered; expand league/settings and parser-to-storage interactions |
| Global hotkey companion | `test_settings.py`, `test_price_check.py`, `test_ingame_companion.py` | Dedicated tests now cover normalization, Win32 key mapping, URL handoff, unsupported platform, successful registration/event/open/unregister, registration conflict, pointer-sized Unicode clipboard handles and clipboard-open failure. Real Windows/game acceptance remains open until packaged manual test. |
| Settings and hotkey persistence | `test_settings.py` | Add cross-screen propagation and restart/API integration coverage |
| Scanner | `test_scanner.py`, `test_scanner_api.py` | Add interaction coverage with source/league/price-kind isolation and portfolio/alerts consumers |
| Price alerts | `test_price_alerts.py` | Audit worker-to-alert-to-notification/history lifecycle; add end-to-end trigger and deduplication coverage |
| Paper trading / portfolio | `test_paper_trading.py`, `test_paper_api.py` | Add FX unknown/stale data, risk-settings interaction and restart/ledger regression scenarios |
| SQLite storage | `test_storage.py`, `test_mod_storage.py` | **Gap:** broad migration-from-previous-release, constraints, backup/restore and multi-feature persistence audit |
| Background worker / source client | `test_worker.py`, `test_poe_ninja.py` | Add worker-to-alert/scanner/mod-intelligence interaction, restart and duplicate-cycle tests |
| Currency Pulse | `test_currency_pulse.py`, `test_currency_pulse_api.py` | Add cross-workspace integration with exchange matrix/opportunity display |
| Exchange Matrix | `test_exchange_matrix.py`, `test_exchange_matrix_api.py` | Add currency quote/league/source cross-feature regression |
| Market Regime | `test_market_regime.py`, `test_market_regime_api.py` | Validate stored real-data shape and integration with market refresh lifecycle |
| Mod Intelligence | `test_mod_valuation.py`, `test_mod_api.py`, `test_mod_storage.py` | Add parser → exact combo → persisted observation → UI/API integration |
| Crafting EV | `test_crafting_ev.py` | Add API contract, saved-strategy persistence and market-value input interaction |
| Research queue | `test_research_queue.py` | Add worker/queue/storage lifecycle and restart recovery |
| Native desktop shell | no dedicated desktop-shell test found | **Gap:** startup readiness, port conflict, WebView failure, graceful shutdown |
| Launcher / updater | `test_launcher.py` | Expand mocked release download, digest mismatch, safe extraction, rollback, version/no-update and missing payload tests |
| Frontend | `test_ui.py`; Node syntax checks | **Gap:** syntax validation is not UI behavior testing; add executable JS/UI tests for navigation, loading/error states, clipboard handoff and API failures |
| Windows installer / portable packaging | workflow build steps only; `test_launcher.py` | **Gap:** packaged-artifact smoke test and install/uninstall/update/data-preservation automation |

## Work completed in this audit pass\n\n- Added `tests/test_ingame_companion.py` covering supported/invalid shortcut normalization, modifier and function/navigation key mapping, complete URL encoding, empty clipboard and oversized clipboard rejection. Commit: `803ad8dc8a2797c5136daa75e045f7ccae1b63ec`. CI for this exact commit has not yet been observed; do not treat these tests as verified until its run passes.\n\n## Immediate priorities

1. **P0 — In-game Price Checker path:** copied item fixture → parser → hotkey URL → local app route → prepared item → official trade search URL; automated listener and clipboard tests now exist. Still required: verify the latest clipboard fix in CI and perform a real Windows/game handoff acceptance test.
2. **P0 — Windows app startup:** launcher → update check → checksum verification → app executable → backend health → desktop window; test port conflict, failed health check, missing WebView, failed update and rollback.
3. **P1 — Feature interactions:** settings/league propagation; worker → storage → scanner/alerts/market regime/mod intelligence; paper wallet ↔ FX ↔ risk settings; saved crafting strategy ↔ exact mod valuation.
4. **P1 — Database upgrades:** create databases from supported prior schemas, migrate, reopen and verify all user data/settings/ledger/history remain intact.
5. **P1 — Frontend behavior:** automated tests for actual user actions and API response states, not syntax-only checks.
6. **P2 — Packaged Windows acceptance:** installer and portable smoke tests on Windows CI, plus final interactive acceptance on a real user machine.

## Rules for audit status

- `Existing` means a related test file exists, not that coverage is complete.
- `Gap` means no dedicated test or no evidence of the required integration test was found in the initial inventory.
- Do not mark an area complete until test assertions have been inspected and the required tests pass.
- Manual game/UI checks must remain explicitly open where CI cannot reproduce the actual game or desktop session.
- Update this document whenever the test inventory or coverage status changes.
