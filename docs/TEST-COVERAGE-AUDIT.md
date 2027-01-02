# Test Coverage Audit — PoE 2 Market Terminal

Last audited: 2027-01-02  
Branch: `main`  
Latest quality verification: workflow `53320975154`, commit `b4361abf6c114ade773ef42747e969e502903367`

This is a working inventory, not a claim that every behavior is fully tested. A listed test file proves only that a test area exists; its assertions and interaction coverage must still be reviewed. Items marked as gaps remain open until verified.

## Latest verified quality baseline

- Latest verified quality gate (workflow run **53320975154**), commit `b4361abf6c114ade773ef42747e969e502903367`: **342 Python tests passed**, 5 warnings; total Python coverage **88%**; Ruff, frontend utility behavior, JavaScript syntax, dependency audit and distribution validation passed.
- Total measured Python coverage: **87%**.
- Ruff check/format, frontend utility behavior and JavaScript syntax checks, `pip-audit` (no known vulnerabilities), Python distribution build and metadata validation passed.
- Worker → SQLite → scanner → Mod Intelligence / Market Regime and verified Price Checker → scanner / portfolio integration paths have regression coverage.
- Alert history API coverage includes read-state updates, unread-only filtering, missing-event handling and an unread counter that remains accurate beyond the 100-event history page. Frontend contract coverage verifies the read action and the separate unread-count endpoint. A worker-to-market API regression also verifies that a saved league selection reaches the provider on the next sync and is reflected in persisted observations. Alert API lifecycle coverage verifies create/pause/resume/expiry/delete and event cascade behavior. Paper risk storage now rejects non-finite values in addition to invalid numeric bounds. Frontend contract coverage also verifies the paper trade submit path, loss-warning threshold, 60-second refresh-driven alert polling and notification click-through to the matching event.
- poe.ninja request diagnostics include the exact request target, response preview and available server/CDN correlation headers. The reported live HTTP 500 still needs reproduction on the affected Windows machine.
- Windows native build, portable/installer assembly, package smoke tests and release publication all passed in workflow run **53206812668**.
- Latest published release is **v0.1.108** ([GitHub release](https://github.com/OPuder/PoE-2-Market-Terminal/releases/tag/v0.1.108)).
  - [Portable ZIP](https://github.com/OPuder/PoE-2-Market-Terminal/releases/download/v0.1.108/PoE2MarketTerminal-Portable-win-x64.zip)
  - [Windows installer](https://github.com/OPuder/PoE-2-Market-Terminal/releases/download/v0.1.108/PoE2MarketTerminal-Setup-win-x64.exe)
- These CI checks include package smoke tests and an upgrade/data-preservation path, but do not prove interactive GUI behavior, real PoE clipboard/hotkey behavior, live provider availability or notification/audio delivery while minimized on the user's own Windows installation.

## Backend modules and test mapping

| Production area | Test coverage / current assessment |
|---|---|
| Market models | `test_market.py`; continue reviewing normalization, invalid values and identity boundaries. |
| Item text parser | `test_item_import.py`; representative game clipboard fixtures and malformed variants remain important. |
| Price preparation / manual listing | `test_price_check.py`; API path covered, but full game-to-URL acceptance remains open. |
| Global hotkey companion | `test_ingame_companion.py`; shortcut normalization, Win32 key mapping, URL handoff, unsupported platform, successful registration/event/open/unregister, conflicts, pointer-sized Unicode clipboard handles and clipboard-open failure are covered. Real PoE/Windows acceptance remains open. |
| Settings and hotkey persistence | `test_settings.py`; cross-screen propagation and restart/API integration remain open. |
| Scanner | `test_scanner.py`, `test_scanner_api.py`, `test_feature_integration.py`; source/league/price-kind isolation, exact identity across category metadata variation, non-finite/future rejection and verified Price Checker → scanner integration covered. |
| Price alerts | `test_price_alerts.py`, `test_price_alerts_api.py`, `frontend-ui.test.cjs`; storage lifecycle, deduplication/rearming, modifier filters, matcher branches, worker-to-alert interaction, API pause/resume, expiry and event cascade deletion are covered. Frontend utility tests ensure unnormalized Chaos/Exalted quotes are never mislabeled as Divine. Browser notification click-through and reusable audio-context behavior are implemented; the audio context is primed on the first pointer/keyboard gesture to support later background alerts. Packaged WebView2 notification/audio and minimized-window acceptance remain open. |
| Paper trading / portfolio | `test_paper_trading.py`, `test_paper_api.py`, `test_storage.py`; weighted-average buys, partial sells, Exalted/Chaos sale FX, wallet credit, realized P&L, restart persistence, risk limits, estimate exclusion, stale/future FX rejection, active-league/freshness-scoped mark-to-market, persistence of risk settings and rejection of non-finite risk values are covered; packaged Windows acceptance remains open. |
| SQLite storage | `test_storage.py`, `test_mod_storage.py`, `test_database_backup_api.py`; schema versioning, refusal of newer unsupported schemas, historical v0.1.6 migration, v3-to-v4 Farm Research table upgrade, broad data preservation, backup/restore round-trip, invalid-backup safety and automatic pre-restore safety copy are covered. Other intermediate historical schemas and live user-machine recovery remain open. |
| Background worker | `test_worker.py`; lifecycle/restart, overlap protection, league selection, recovery/backoff, rate-limit cooldown and worker-to-alert integration are covered. Coverage: 84%. New API tests verify partial-sync category errors, worker status propagation, provider HTTP 500 mapping and `Retry-After` preservation. Partial persistence failure and loop-stop behavior remain open. |
| poe.ninja client | `test_poe_ninja.py`; HTTP cache/304, 429, network/JSON failures, league parsing and all supported collection categories are covered. Coverage: 86%. More provider edge cases remain open. |
| Currency Pulse | `test_currency_pulse.py`, `test_currency_pulse_api.py`; source isolation, league/quote/type separation, non-finite exclusion and source provenance are covered. Frontend feed preserves source/league identity and omits neutral signals. |
| Exchange Matrix | `test_exchange_matrix.py`, `test_exchange_matrix_api.py`; source/league/quote-currency isolation, listing-only inputs, non-finite rate exclusion, source provenance and API league normalization are covered. Frontend feed preserves pair/source/quote identity and freshness. |
| Market Regime | `test_market_regime.py`, `test_market_regime_api.py`; workflow #476 verifies worker snapshots persist and feed the Market Regime API alongside scanner and Mod Intelligence. Other source/league/quote-currency and long-history scenarios remain open. |
| Mod Intelligence | `test_mod_valuation.py`, `test_mod_api.py`, `test_mod_storage.py`, `test_scanner_api.py`; source-specific combo/base medians, same-source scanner context, source-specific Crafting EV references, exact combo persistence and API behavior are covered. |
| Crafting EV | `test_crafting_ev.py`; API contract, saved-strategy persistence, exact Mod Intelligence market context, league/tier/freshness/price-kind and same-source base/target comparison are covered; frontend market-context presentation remains open. |
| Research queue | `test_research_queue.py`, `test_worker.py`; exact worker promotion, tier/mod/league isolation, estimate/stale exclusion, ready-to-stale expiry, partial-sync safety, UI refresh wiring and database-reopen persistence covered. Workflow `53206475519` passed; Windows v0.1.97 package build and smoke tests passed. |
| Native desktop shell | `test_desktop_app.py`; successful startup/shutdown, occupied port, failed health readiness, missing WebView and WebView startup failure are covered. Real Windows desktop session remains open. |
| Launcher / updater | `test_launcher.py`; version/no-update, release download, SHA-256 mismatch, safe extraction, missing executable, rollback, fallback launch and readable error messages are covered. Packaged in-place update acceptance remains open. |
| Frontend | `test_ui.py` plus Node utility behavior tests; complete/partial sync summaries and category-level error details are covered. Navigation, full rendered loading/error states, clipboard handoff and broader API-failure interactions remain open. |
| Windows installer / portable | `.github/workflows/ci.yml`; run #497 built both packages, smoke-tested portable and installer packages, and successfully published v0.1.45. Real interactive startup, installed in-place update and user-data preservation on the user's PC remain open. |

## Implemented increment — fee-aware profit calculator v1 (CI verification pending)

- New `POST /api/profit/calculate` endpoint calculates manual buy/sale scenarios in Divine equivalents.
- Currency conversion accepts only the existing local fresh-rate store (24-hour maximum); missing Exalted/Chaos rates remain unavailable.
- Gross profit is distinct from net profit. Net is withheld until both percentage and fixed fee inputs are explicitly supplied; zero is accepted only as a user-entered assumption.
- Percentage/fixed fees are not represented as official PoE2 fees. Listing prices, completed-trade references and manual estimates retain separate warnings.
- New tests cover calculation arithmetic, quantity, fee completeness/validation, FX conversion and missing FX, break-even, price-basis warning, API freshness window and UI contract. CI verification pending.

## Work completed in this audit pass

### Verified — portfolio mark-to-market scope (workflow #540 quality gate)

- Position market marks now require a fresh listing/completed-trade observation from the active league (36-hour maximum age; 5-minute future tolerance).
- Estimates, other leagues, stale records and implausibly future-dated records cannot value an open position.
- Position responses expose quote currency and observation age alongside source, league, timestamp and price kind.
- Workflow #540 passed **218 Python tests at 86% total coverage**; Ruff, frontend behavior/syntax, dependency audit and Python distribution validation passed. Windows package/release job remains pending.
- Regression test covers unavailable marks and fresh listing/completed-trade selection.

### Verified — Crafting EV ↔ Mod Intelligence (workflow #533 / release v0.1.51)

- Added exact `target_mods` matching and a reference-only market context to `POST /api/crafting/ev`.
- Integration test seeds base and exact-combo observations, then verifies listing/completed-trade separation, premium calculation, league/tier isolation, stale/estimate exclusion, and unchanged manual probability/EV inputs.
- Frontend accepts exact target modifiers, restores them from saved strategies, and renders listing/completed-trade context separately; `test_ui.py` checks the UI contract.
- Workflow #533 passed **217 Python tests at 85% coverage** and published Windows release v0.1.51. Interactive Windows acceptance remains open.

## Latest verified increments — workflow #516

- Workflow #516 added the worker → scanner → price-alert end-to-end regression, poe.ninja request-target diagnostics, structured sync error handling and correct listing/completed-trade/estimate classification. It passed 206 Python tests at 85% coverage and published v0.1.48 with both Windows assets.

## Earlier verified increments — workflow #497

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


## Candidate review integration — implementation and regression coverage

- The new price-check review endpoint joins the existing Listing Sniper result, exact fresh Mod Intelligence observations and an optional fee-aware profit scenario.
- Mod valuation matching is exact on league/base/family/tier/modifier set and limited to fresh listing/completed-trade records; estimate records are excluded and evidence types remain separate.
- Profit scenario uses the manually entered candidate ask as buy price and a user-entered resale assumption. Gross and net remain separate; net is withheld until both fee fields are entered. No sale probability or guaranteed liquidity is inferred.
- The new candidate-review test module covers the combined logic and API/storage/FX boundary, including missing/stale/mismatched evidence and fee assumptions.
- CI and Windows packaging status: pending verification for the implementing commit.


## Verified integration — Listing Sniper + Mod Intelligence + Profit Calculator (workflow #563)

- Added the candidate-review test module for the unified service and API.
- Exact fresh Mod Intelligence matching checks league, base, family, tier and the complete modifier set; estimates and stale records are excluded.
- Asking-listing and completed-trade Mod Intelligence rows remain separate.
- Optional resale scenario reuses the fee-aware Profit Calculator; gross is shown separately and net is unavailable until both fee assumptions are entered.
- Workflow #563: 243 Python tests passed, 85% coverage; Ruff, frontend behavior/syntax, dependency audit and distribution checks passed.
- Windows native build, portable/installer smoke tests and publication of v0.1.59 passed.
- Remaining manual acceptance: launch and inspect the new review flow in the installed Windows application; real trade-site liquidity and actual completed-sale outcomes cannot be established by automated tests.


## Current acceptance policy — functional completion before visual overhaul (2027-01-01)

The user has inspected the Windows application and considers its appearance broadly acceptable for continued functional work, but several workspaces and controls are not yet understood or fully trusted. Keep the full redesign last. Before final UX, map every visible control to its handler, API, service, persistence/source and test. Identify static sample values, placeholders and disconnected controls. Prepare a guided final acceptance checklist so the user can assess expected behavior without reverse-engineering the app. Portfolio guardrails are not verified until frontend behavior tests and CI pass.


## Alert history API verification — 2027-01-01

- Added an API integration test that creates two distinct alert events through real stored observations, marks one event as read, verifies that `unread_only=true` returns only the remaining event, and checks that a missing event returns HTTP 404.
- Added a frontend contract test for the history read control, its POST endpoint and subsequent history refresh.
- This verifies the backend/UI request contract; it does not prove that native Windows notifications, audible output or minimized-window behavior work in a packaged WebView2 session.


## Unread alert counter — 2027-01-01

- Added `GET /api/alerts/events/unread-count`, backed by a SQLite `COUNT(*)` query, so the unread badge is independent of the 100-entry history page.
- The frontend now loads the unread count separately and refreshes it after read-state changes.
- Regression coverage creates 101 alert events, confirms the visible history remains paginated to 100, and verifies the badge endpoint still reports all 101 unread events.


## Alerts, paper-risk and frontend wiring regression — 2027-01-01

- Alert API lifecycle test covers creation, event generation, pausing, resuming/rearming, deletion with event cascade, and automatic disabling after expiry.
- Paper risk-setting persistence now rejects NaN and infinite numeric limits before writing to SQLite; regression tests confirm invalid values cannot overwrite a previously valid configuration.
- Workflow `53194111735` passed 281 Python tests at 87% total coverage. Ruff, frontend utility/syntax checks, dependency audit and distribution validation passed.
- Follow-up workflow `53194411587` passed 283 Python tests at 87% total coverage. New frontend source-contract tests verify paper trade form → `POST /api/paper/trades` → portfolio render, loss-warning threshold handling, periodic refresh-driven alert polling, new-event notification dispatch and click-through to the matching history event. The application change was packaged and published as v0.1.83; native build, portable/installer smoke tests and publication all passed in workflow `53194298006`.


## Settings-to-workspace and worker league propagation regression — 2027-01-01

- The Settings form previously updated the saved settings and league chip but did not refresh shared workspace data. Scanner, portfolio marks, market regime and currency views could therefore remain on the previous league until the user pressed Refresh or restarted the app.
- The save flow now awaits the normal dashboard refresh after a successful settings PUT. This reloads the active league and all dependent data without forcing an additional poe.ninja sync.
- `tests/test_ui.py::test_saving_settings_refreshes_league_dependent_workspace_data` verifies that the settings submit handler invokes this refresh.
- `tests/test_worker.py::test_settings_api_league_change_flows_through_worker_into_market_api` covers saved league selection → settings API → next worker run → provider league argument → persisted market observation → market API response.
- Workflow `53193363134` passed 280 Python tests at 86% coverage. The run was test-only; the Windows package/release job was skipped.



## Farm Research repeated-sample statistics — verified workflow 53198389159 (2027-01-01)

- Added a history aggregation service and `GET /api/farm-research/summary` endpoint, with no database schema change.
- Samples are isolated by activity + league + exact non-zero reward valuation-basis signature. Only fully priced, finite batch-level net-per-run results contribute to statistics.
- Reports mean, median, min/max, standard deviation, priced/unpriced sample counts and represented run counts.
- A 95% Student-t interval is withheld until at least five fully priced saved batches exist. It describes the mean of recorded batch means only; it is not a forecast or drop-rate estimate.
- Regression tests cover the minimum sample threshold, incomplete and non-finite data, activity/league isolation, persisted API aggregation and frontend rendering.
- Workflow `53198389159` passed 297 Python tests at 87% coverage; Windows release v0.1.87 native build, installer/portable smoke tests and publication succeeded. Interactive Windows acceptance remains open.


## Farm Research valuation-basis isolation — 2027-01-01

- The repeated-sample aggregator now partitions by activity, league and the exact non-zero reward-name → valuation-basis signature.
- `completed_trade`, `listing` and `manual_estimate` evidence are never pooled into the same statistics group. Mixed combinations remain distinct.
- The API/UI summary exposes the valuation basis for each group.
- Added service-level and persisted API regressions covering basis separation. Workflow `53198389159` passed; release v0.1.87 includes this change.


## Research queue worker lifecycle — 2027-01-01

- Worker sync now advances queued/stale tasks only when a fresh exact Mod Intelligence observation matches family, base, tier, league and complete modifier set.
- Only listing/completed-trade observations qualify. Estimates, stale/future observations and non-matching combinations do not advance a task.
- A ready task becomes stale when a later complete refresh no longer has fresh matching evidence. Partial category failures do not falsely stale tasks. Manual `observed`/`failed` states are not overwritten.
- Added worker, persistence and frontend refresh regressions for exact matching, evidence quality, expiry, partial-sync safety and restart recovery. Workflow `53206475519` passed 314 Python tests at 87% coverage; Windows v0.1.96 package build and smoke tests passed.


## Unified market-signal pipeline — verified quality gate 53205497447

- Currency Pulse groups history by item, exchange type, quote currency and source within the selected league. A source change cannot create a synthetic momentum signal.
- Exchange Matrix already scopes pairs by source, league and shared quote currency; invalid/non-finite input quotes are now rejected before pair generation.
- Scanner history is isolated by exact item identity, source, league and price kind. It rejects estimates, non-finite normalized prices and observations more than five minutes in the future. Category metadata variation alone does not split an otherwise exact item identity.
- The Opportunity Cockpit now carries source, league, price kind, quote basis, sample count and observation age from all three signal families. IDs include source/league/quote dimensions.
- Shared dashboard refresh always reloads Scanner before rendering, including on Overview. A failed scanner request clears previous results and shows an explicit unavailable state.
- API tests cover source isolation and trimmed league overrides; frontend tests cover provenance and unique source identity; UI source-contract tests cover refresh/error behavior.
- Workflow `53206475519` passed **314 Python tests**, **87% coverage**, Ruff, frontend tests/syntax, dependency audit and distribution checks. Windows v0.1.96 was published after native build, installer/portable assembly and package smoke tests.


## Mod Intelligence source provenance — verified workflow 53206475519

- Combo summaries now partition by exact base, league, source, price kind, quote currency, item family, tier and complete modifier set.
- Base-only medians are scoped to the same source as the combo; a listing from one provider cannot inflate or suppress another provider's premium.
- Scanner enrichment requires an exact source match in addition to base, league, family, tier, modifiers, price kind and quote currency. If no same-source context exists, the scanner does not attach an unrelated valuation.
- Crafting EV returns distinct source-specific listing/completed-trade market observations; its base/target premium comparison only uses a base observation from the same source.
- Unit, persisted API, scanner-context and Crafting EV regressions passed. Workflow `53206475519`: **314 Python tests**, 87% coverage, Ruff, frontend checks, dependency audit and distribution validation passed. Windows v0.1.96 native build, installer/portable assembly and smoke tests passed in workflow `53206812668`.


## Paper portfolio FX consistency and execution provenance — workflow 53208597260 / v0.1.97

- Portfolio FX valuation now selects evidence from one provider and one price basis (listing or completed trade) for the active league. It does not construct a wallet value by mixing providers or mixing listing prices with completed-trade prices.
- When no single evidence group covers every non-zero currency balance, the affected rates remain unavailable and total cash/equity valuation is withheld rather than presented as a misleading partial total.
- New paper transactions persist the FX source, price kind, observation timestamp and league used to convert the transaction into Divine. The API returns rate evidence; the UI shows the provider/basis/age and transaction-level provenance. Legacy rows remain readable and are labelled as provenance unavailable.
- SQLite schema v5 adds the FX provenance columns using additive migrations. Existing wallet, ledger, market observations and prior transaction data remain intact; backup/restore migration continues to validate the current schema.
- Regressions cover source/basis isolation, incomplete cross-provider coverage, active-league behavior, stored transaction provenance, UI presentation and schema migration.
- Workflow `53208597260`: **316 Python tests passed**, **87% coverage**, Ruff, frontend utility/syntax checks, dependency audit and Python distribution validation passed.
- Windows v0.1.97 native build, installer/portable assembly, package smoke tests and release publication passed. This does not replace interactive Windows acceptance.

## Observation history and duplicate sync regression — 2027-01-02

- `MarketStore.add_observation_if_new` and `add_mod_observation_if_new` now avoid inserting an exactly identical serialized payload twice. Existing row IDs are reused; a newly inserted market row alone triggers alert evaluation.
- Worker sync results distinguish inserted records from exact duplicates for both market and Mod Intelligence observations.
- Added storage tests for idempotent market/mod inserts and a worker regression that runs the same fixed snapshot twice and checks row counts and accounting.
- CI status: pending for the implementation commits. No retention deletion has been introduced; safe retention policy and cleanup preview remain unimplemented and are not counted as covered.

## Retention preview regression — 2027-01-02

- The existing `/api/data/retention` endpoint is explicitly read-only. It reports row totals and oldest/newest timestamps across market observations, Mod Intelligence observations, alerts, Farm Research runs, paper transactions, research tasks and crafting recipes.
- Only market and Mod Intelligence observations are currently counted as potential age-based retention candidates. Protected business/history tables are reported for visibility but are not eligible for cleanup.
- Added storage tests for old-observation candidate counts, non-candidate protected tables, no deletion side effects and invalid retention-age values. Added API tests for the response contract and 422 validation.
- Follow-up CI verification is pending. No deletion mechanism or user-facing Settings UI has been added.


## Settings retention and sync diagnostics — 2027-01-02

- Retention-preview storage/API tests cover candidate counts, read-only behavior, protected tables and invalid thresholds. UI contract tests cover threshold controls and the read-only API integration.
- Sync diagnostics UI contract test verifies category counts/errors, partial status, market and Mod Intelligence inserted/duplicate accounting, and rendering from the worker status response.
- Preceding baseline workflow `53228290175` passed the quality gate and Windows packaging and published `v0.1.102`. This diagnostics UI change still requires a fresh CI run and Windows package smoke tests.
- Interactive acceptance is still required for real provider data and partial-failure presentation. No deletion behavior is covered or implemented.


## Restore migration and retention reference regression — workflow 53317694329

- Added an API-level legacy restore test for a schema-v3 backup. It verifies current schema-v5 migration, recreation of the Farm Research table and preservation of profile and market history.
- Added a retention API regression with an old market observation referenced by a persisted alert event. The read-only preview reports it as protected and reduces the eligible market-observation count accordingly.
- Mod Intelligence history is explicitly protected in the retention policy. No destructive cleanup API or automatic deletion was added.
- Workflow `53317694329`: **334 Python tests passed**, **88% coverage**; Ruff, frontend utility checks, JavaScript syntax, dependency audit, Python distribution build and metadata validation all passed.
- The Windows packaging job for the exact latest commit is pending. The last confirmed published release is v0.1.105; no later release is claimed.
- Remaining acceptance: validate restore on a real Windows installation and, before any future deletion feature, test safety backup, worker pause/restart, transaction rollback and all reference paths.

## Verified — historical price scenario integration (workflow 53320975154)

- `tests/test_price_scenarios_api.py` covers persisted-observation API behavior, source and price-kind isolation, league selection, invalid query parameters and empty history.
- `tests/test_ui.py` verifies the scenario table, API refresh contract, rendered state and empty-history fallback.
- Workflow `53320975154`: **342 passed**, **88% coverage**, Ruff, frontend behavior/syntax, dependency audit and distribution checks passed.
- The application implementation is in release `v0.1.108`; this test-only follow-up correctly skipped redundant Windows packaging.
- Remaining: real stored-data review in the packaged app; no automated test can confirm the user's actual feed coverage or usefulness of the displayed scenario distribution.


## Verified — portfolio/risk/FX and packaged Windows smoke (workflow 53323549166)

- Added cross-workspace API coverage for the paper wallet, active-league FX, completed-trade market marks, risk warnings, Standard → Hardcore isolation and separation from the real stash profile.
- Added schema-v4 → v5 migration regression preserving player profile, settings, market history and paper transaction history while applying safe defaults to new columns.
- Added a packaged native EXE smoke mode and CI execution of the built Windows application. The test starts the API without WebView2, checks health, shuts down cleanly and verifies the SQLite database was initialized.
- Workflow `53323549166`: **347 Python tests passed**, **88% coverage**, Ruff, frontend behavior/syntax, dependency audit and Python distribution validation passed.
- Windows build, native API smoke, portable/installer assembly, previous-version installation, in-place upgrade, uninstall and user-data preservation all passed. Release **v0.1.110** is published.
- Still requires interactive acceptance on the user's Windows session: actual notifications/audio/click-through while minimized, live feed diagnostics and one real backup/restore walkthrough.
