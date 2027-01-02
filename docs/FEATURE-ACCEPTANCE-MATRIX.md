# Feature acceptance matrix

Last source audit: 2027-01-02  
Branch: `main`  
Latest test verification: workflow `53320975154` — 342 tests, 88% coverage  
Latest published application: `v0.1.108`

This is a source-level acceptance inventory, not a claim that every feature has been manually verified in the packaged Windows application. Statuses distinguish code wiring, automated evidence and desktop acceptance.

## Status definitions

- **Implemented + connected** — visible UI action is traced to a frontend handler and backend/API behavior, with relevant automated coverage inspected.
- **Implemented; desktop verification open** — backend/UI wiring and automated coverage exist, but real packaged-app behavior still needs a Windows check.
- **Partially connected** — the calculation or data path exists, but an important part of the promised workflow is manual, incomplete or constrained.
- **Placeholder / not connected** — visible affordance or wording exists without a complete functional path.
- **Broken** — reproducible failure currently prevents the intended workflow. No feature is labelled broken solely because a manual test is outstanding.

## Workspace matrix

| Workspace / control | UI → API → service / persistence | Evidence and limitations | Status |
|---|---|---|---|
| Overview | `app.js` shared refresh loads `/api/health`, market observations, profile, paper, settings, Currency Pulse, Exchange Matrix, Market Regime, worker status and the active-league Scanner feed. | Every shared refresh now reloads Scanner before rendering the cockpit, regardless of the active workspace. A failed scanner request clears old candidates and displays an unavailable state rather than leaving stale results. Frontend and API regressions cover this path. Windows v0.1.97 native build, portable/installer assembly and package smoke tests passed; interactive runtime acceptance remains open. | Implemented; desktop verification open |
| Opportunity cockpit | Unified feed composes Scanner, Currency Pulse and Exchange Matrix results; scanner Mod Intelligence context is attached only for the same source. Review actions use the existing Market/Price Checker navigation; research queue actions POST to `/api/research-queue`. | Every card retains source, league, price kind, quote basis, timestamp/age and sample count. Card identity includes source and quote/league dimensions. Mod context and base premium are source-scoped; no source is silently substituted. This remains a research feed, not an automated trade executor. The source-consistent signal pipeline and source-scoped Mod Intelligence follow-up are included in v0.1.96; native build, installer/portable assembly and package smoke tests passed. | Implemented; desktop verification open |
| In-game price check | Item form → `/api/price-check/prepare`; evaluation/review → `/api/price-check/evaluate` and `/api/price-check/review`; user-confirmed ask → `/api/price-check/observations` → SQLite. Official trade site opens separately. | Parser, API, candidate review and integration tests exist. User must paste a real in-game Ctrl+C item, inspect official trade results manually and save only a verified asking price. No automatic trade-site scraping or completed-sale claim. | Implemented; desktop verification open |
| Market explorer | UI loads `/api/market/observations`; category, price-kind and search filters are client-side; compare/preview actions operate on returned observations. | Market history is based on stored snapshots and user-verified listings. Listings, completed-trade references and estimates must remain distinct. | Implemented; desktop verification open |
| Currency Pulse | `/api/market/currency-pulse` derives listing momentum from stored currency/exchange snapshots. | History is isolated by item, exchange type, quote currency, league and source; finite, fresh observations only. The response retains source, quote currency, sample count, baseline, momentum and age. Neutral results stay out of the Opportunity Cockpit. It is not an executable quote or profit forecast. Unit/API/frontend provenance tests passed in workflow `53206475519`. | Implemented; desktop verification open |
| Exchange Matrix | `/api/market/exchange-matrix` derives indicative pairwise rates from comparable stored listing snapshots. | Rates are isolated by source, league and quote currency. Source, quote basis, sample count, timestamp, age and confidence flow into the cockpit. Invalid/non-finite rates are excluded. Aggregate one-sided snapshots do not prove executable arbitrage or guaranteed fills. Unit/API/frontend provenance tests passed in workflow `53206475519`. | Implemented; desktop verification open |
| Market regime | UI loads `/api/market/regime`; backend derives per-asset movement and category breadth from comparable stored listing snapshots. | Per-asset series remain isolated by category, source, league and quote currency. It describes the tracked sample, not the whole economy or executable liquidity. | Implemented; desktop verification open |
| Historical scenario ranges | Market Regime refresh loads `/api/market/price-scenarios`; backend summarizes persisted adjacent price changes and renders median, P10–P90, observed extremes, interval count and history span. | API integration tests cover persisted SQLite history, league/source/price-kind isolation, invalid query parameters and empty history. UI contract verifies the table and fallback. Ranges are irregularly spaced historical evidence, not forecasts or fixed-horizon probabilities. Workflow `53320975154`: 342 tests, 88% coverage. Live packaged-data review remains open. | Implemented; data acceptance open |
| Market scanner | UI loads `/api/scanner/opportunities`; backend compares each exact item identity with its prior baseline, isolated by source, league and price kind, using Divine-normalized values only when conversion is known. | Estimates, non-finite prices and implausibly future-dated observations are excluded. Source changes cannot create artificial discounts. Exact base/family/tier/mod identity is retained; category labels alone do not split the same item. Mod Intelligence enrichment additionally requires the same source. Scanner is refreshed on every shared market refresh. Source-isolation and verified-listing regressions passed in workflow `53206475519`; source-matched Mod context regressions passed in `53206475519`. | Implemented; desktop verification open |
| Mod intelligence | `mod-lab.js` loads `/api/mods/valuations`; item parsing uses `/api/mods/parse-item`; manual observations and regex use `/api/mods/observations` and `/api/mods/regex`. Tablet/Waystone combinations can enter research queue. | Statistics are partitioned by exact base, league, source, price kind, quote currency, family, tier and full modifier set. Base-premium comparisons use only the same source. Scanner context is attached only when source also matches; Crafting EV returns source-specific market rows. Thin samples remain weak evidence. Workflow `53206475519` passed source-isolation unit/API/scanner/crafting regressions. Windows v0.1.96 build and package smoke tests passed. | Implemented; desktop verification open |
| Crafting EV | Form → `/api/crafting/ev`; dynamic outcome editor supports 2–10 mutually exclusive outcomes; strategies save/load/compare/delete through `/api/crafting/recipes` and SQLite. | Calculation uses user-entered outcome probabilities and expected sale values. It does **not** discover true affix odds or guarantee sale prices. Exact market context is reference-only and now keeps base/target comparisons within the same source, league, tier and price kind. Batch-size helper uses manually entered inventory dimensions. | Partially connected — probability source remains manual |
| Farm run economics | Manual sample form → `/api/farm-research/runs` → validated calculator → SQLite history; repeated-sample summary → `/api/farm-research/summary`; edit/delete API; shared database backup/restore. | Stores original assumptions and calculated result; aggregates only fully priced batch samples by exact activity + league; reports mean, median, observed range and a 95% Student-t interval only after five saved batches. Incomplete samples are counted but excluded. Interval describes saved batch means, not future runs or drop odds. New unit/API/UI regression tests are included; Workflow `53198389159` passed the 297-test quality gate; Windows v0.1.97 package smoke tests passed. | Implemented + connected; desktop acceptance open |
| Research queue | Mod Intelligence → `/api/research-queue/suggestions` → evidence-gap suggestions; user adds an exact candidate to `/api/research-queue` → SQLite; worker snapshot → exact base/family/tier/mod/league match → automatic `ready_for_review` or `stale` status. | Suggests stale, low-sample and unpriced Tablet/Waystone combinations from stored observations. Evidence stays isolated by source, price kind and quote currency; estimates, future records and missing tiers are excluded. Existing queued tasks are suppressed. Candidate review remains manual; no official trade query is sent. Workflow `53325549317` passed 352 tests including exact identity, evidence-boundary and API validation cases. Watchlist-only targets without observations and packaged desktop review remain open. | Implemented + connected; desktop acceptance open |
| Watchlist | Form and controls use `/api/alerts` CRUD; worker evaluates watch targets against fresh observations and persists events; UI reads `/api/alerts/events`. | Watchlist and alert tests cover storage lifecycle, rearming, matching and worker integration. API lifecycle coverage now verifies create → trigger → pause → resume → re-trigger → delete, event cascade deletion and expiry disabling. API regression coverage exercises event read state, unread-only filtering, missing-event responses and an unread counter that remains accurate beyond the 100-event history page; frontend contract coverage verifies the read action and unbounded counter endpoint. The 283-test quality gate passed; Windows v0.1.79 packaging/smoke tests passed in the preceding application release run. Must still verify actual refresh cycle, notifications and deduplication in Windows. | Implemented; desktop verification open |
| Alerts / notifications | Alert rules/events use API + SQLite. `notifyAlertHit()` sends a notification when host permission and the saved preference allow it, primes a reusable AudioContext on the first pointer or keyboard gesture so later background alert sounds are not dependent on a fresh user gesture, and focuses the app / opens Alerts / scrolls to the matching history event when a notification is clicked. The test button reports which channels actually ran or why they did not. | Notification and alert history now format the observed quote safely; unnormalized native currencies are never labelled as Divine. Browser/host permission and audio autoplay policy can still block delivery; real packaged Windows delivery and background/minimized behavior remain unverified. | Implemented; desktop verification open |
| Paper portfolio | Profile/stash → `/api/profile`; initialize/trades → `/api/paper/initialize`, `/api/paper/trades`; risk settings → `/api/paper/risk-settings`; portfolio reads `/api/paper`. SQLite stores wallet, ledger, risk settings and FX execution provenance. | FX wallet valuation selects one shared provider + price kind in the active league; listings and completed trades cannot be mixed. If no single evidence group covers every held currency, total cash valuation stays unavailable. New paper transactions persist FX source, price kind, observed-at timestamp and league; UI exposes rate and transaction provenance. Schema v5 migrates existing databases automatically. Workflow `53208597260`: 316 tests, 87% coverage; Windows v0.1.97 installer/portable smoke tests passed. Interactive desktop acceptance remains open. | Implemented; desktop verification open |
| Data sources | League lookup → `/api/sources/poe-ninja/leagues`; manual sync → `/api/sources/poe-ninja/sync`; worker periodically calls poe.ninja economy API and stores observations. | Provider is `https://poe.ninja/poe2/api/economy`; primary exchange category failure stops a sync, secondary category failures are reported as partial; the background-worker status now displays the failed-category count directly rather than hiding it only in a hover tooltip. Exchange overview rows are stored as aggregate `completed_trade` observations; unique-item stash overviews are `estimate` observations. The public feed does not expose individual item-sale records, so the source card now names that narrower gap explicitly. User-reported HTTP 500 / invalid JSON still requires diagnosis on the affected Windows environment; provider errors now include the exact request target, response preview, and available server/CDN correlation headers (Server, CF-Ray, request/correlation ID, Via, Date). Network errors also retain league/category query context. | Partially connected — completed trades placeholder and provider issue |
| Settings | UI GET/PUT `/api/settings`; league/game mode, hotkey, notification/sound preferences, experience mode and guide flag are persisted. Desktop process starts the Win32 global-hotkey listener; sound/notification delivery is implemented in the frontend. Guided/Pro mode now changes help density, and the optional League-start guide is rendered on Overview when enabled. | Hotkey normalization/listener and frontend utility tests exist. The guide/mode behavior has source-level regression coverage and the 280-test quality gate passed. Runtime effects and packaged Windows acceptance remain open. | Implemented; desktop verification open |
| Database backup / restore | Backup GET `/api/data/backup`; restore POST `/api/data/restore`; storage performs SQLite backup, integrity validation, migration and safety copy before replacement. | API/storage tests include round-trip, invalid backup protection and safety copy. Real Windows file picker and restore/reopen still require desktop acceptance. | Implemented; desktop verification open |
| Windows startup / updates | Desktop launcher, updater workflow and installer/portable pipeline are separate from web API. | CI packaging and smoke tests are present; workflow `53194298006` successfully built the native Windows app, assembled both packages, smoke-tested installer/portable and published v0.1.83. Actual interactive installed-app startup, in-place update and preservation of the user's real data remain manual acceptance items. | Implemented; desktop verification open |

## Visible controls requiring focused verification

| Control / affordance | Expected behavior | Known acceptance point |
|---|---|---|
| Refresh button | Runs a market refresh and updates worker status/data views. | Confirm busy/error/partial state is visible and no stale success is shown. |
| Overview “Edit inventory” | Opens Settings and allows manual Divine, Exalted and Chaos balances to be saved. | Confirm values survive app restart and feed the portfolio initialization flow. |
| Category cards | Open Market Explorer with the selected category filter. | Confirm all four categories map to the expected filter. |
| Price Checker “Analyse item” | Parses copied item and prepares a manual trade search. | Real item text and official trade URL must be checked in Windows. |
| Save verified listing / evaluate candidate | Stores only a user-verified ask; candidate evaluation keeps evidence types and fees explicit. | Confirm estimate or completed-trade reference is never silently written as an ask. |
| Scanner threshold / refresh | Reloads opportunities using selected deviation threshold. | Confirm threshold changes request results and empty states explain insufficient history. |
| Crafting strategy save/load/compare/delete | Persists named assumptions and restores/compares selected strategies. | Confirm loaded values match saved inputs; compare requires 2–4 selected strategies. |
| Alerts enable / test | Requests notification permission; Test alert reports notification support/permission and the saved notification/sound toggles, sends permitted test notifications and primes the reusable local audio context. | Verify actual audible output, notification click-through to the matching event and minimized behavior in the packaged app. |
| Settings save | Persists selected league, mode, hotkey, notification/sound and experience options. | Runtime effects of each setting still need individual tracing. |
| Restore backup | Validates file, asks confirmation, makes safety copy and replaces database. | Verify actual file picker, restart and preserved/restored records on Windows. |

## Test inventory mapped to areas

- Frontend wiring and UI behavior: `tests/frontend-ui.test.cjs`, `tests/test_ui.py`.
- Cross-workspace integration: `tests/test_feature_integration.py`.
- Price check and candidate review: `tests/test_price_check.py`, `tests/test_candidate_review.py`.
- Market provider and resilience: `tests/test_poe_ninja.py`, `tests/test_poe_ninja_resilience.py`.
- Worker and storage: `tests/test_worker.py`, `tests/test_storage.py`, `tests/test_database_backup_api.py`.
- Scanner, regime and historical price scenarios: `tests/test_scanner.py`, `tests/test_scanner_api.py`, `tests/test_market_regime.py`, `tests/test_market_regime_api.py`, `tests/test_price_scenarios.py`, `tests/test_price_scenarios_api.py`.
- Mod intelligence: `tests/test_mod_valuation.py`, `tests/test_mod_api.py`, `tests/test_mod_storage.py`.
- Crafting and research queue: `tests/test_crafting_ev.py`, `tests/test_research_queue.py`, `tests/test_research_suggestions.py`.
- Farm sample economics and history: `tests/test_farm_research.py`, `tests/test_farm_research_persistence.py`, `tests/test_storage.py`, `tests/test_database_backup_api.py`.
- Alerts: `tests/test_price_alerts.py`, `tests/test_price_alerts_api.py`, `tests/frontend-ui.test.cjs` (including native-quote formatting).
- Portfolio and risk: `tests/test_paper_trading.py`, `tests/test_paper_api.py`.
- Settings and desktop: `tests/test_settings.py`, `tests/test_desktop_app.py`, `tests/test_launcher.py`.

## Next implementation order

1. Perform host-dependent Windows acceptance: notification permission, actual sound, notification click-through, and delivery while the app is minimized.
2. Review a real background sync in the packaged app, including selected-league diagnostics and any current poe.ninja provider errors; verify Farm Research summaries against real saved batches.
3. Run one backup → change data → restore → restart walkthrough on the existing Windows installation. Automated migration, integrity, safety-copy and preservation tests already pass.
4. After those checks, complete the final visual UX overhaul and guided user review.

Automated Windows startup, native API health, package assembly, upgrade, uninstall and user-data preservation are covered by workflow 53323549166 and release v0.1.110. These checks do not replace interactive notification/audio testing on the user's Windows session.

## Manual acceptance is not a substitute for tests

The final user checklist will be a short guided walkthrough with exact workspace, action, required data, expected result and known automated coverage. It will be prepared after the functional gaps are closed so the user does not need to reverse-engineer the application.



## Alerts, portfolio guardrails and league propagation regression — 2027-01-01

- Saving application settings now immediately reloads the shared dashboard data through the same refresh path as the global Refresh control.
- This prevents the selected league from being updated in the header while the scanner, portfolio mark-to-market, market regime, currency pulse, exchange matrix or alert history still show stale data from the previous selection.
- The settings submit handler is covered by a frontend source-contract regression test. The worker continues to collect the newly selected league on its next scheduled run; saving settings does not silently trigger an extra provider request.
- Game mode remains a user profile/display preference because supported poe.ninja feeds do not consistently split Softcore and Hardcore; it is not presented as a market-data filter.


## Farm Research valuation-basis isolation — 2027-01-01

- Repeated-sample statistics are now grouped by activity, league and the exact non-zero reward-name → valuation-basis signature.
- A completed-trade sample can no longer be pooled with listing or manual-estimate samples for the same activity and league. Mixed reward-basis combinations also remain distinct.
- The summary displays the valuation basis used by each group. Existing samples without reward-basis detail are isolated under an explicit no-basis label rather than silently mixed with classified samples.
- Unit and persisted-API regression tests cover completed-trade, listing and manual-estimate separation; workflow `53198389159` passed and Windows v0.1.87 package smoke tests succeeded.


## Research queue worker lifecycle — 2027-01-01

- Fresh exact Mod Intelligence observations now advance matching queued/stale tasks to `ready_for_review`. Match key includes family, base, tier, league and complete modifier set.
- Only fresh listing/completed-trade evidence can advance a task. Estimates, stale/future records and mismatched combinations are ignored.
- If a previously ready task no longer has a fresh match on a later complete sync, it becomes `stale`; partial category failures do not falsely stale tasks. The worker does not query the trade site or perform any trading action.
- Queue status and notes survive database reopen. Workflow `53206475519` passed 314 Python tests at 87% coverage; Windows v0.1.96 package build and smoke tests passed.

- Queue status is refreshed with the shared dashboard data cycle, including after a manual sync; no stale UI state is left until an app restart.

## Observation history and sync quality (2027-01-02)

| Area | Implemented behavior | Verification / remaining |
|---|---|---|
| Duplicate observation persistence | Exact identical serialized market and Mod Intelligence payloads are idempotent; existing row ID is returned and no duplicate row is created. Alert matching is evaluated only for newly inserted market observations. Distinct timestamps remain separate historical samples. | Storage regressions and worker repeat-sync regression added; CI pending. |
| Sync accounting | Worker reports inserted and exact-duplicate counts separately for market observations and Mod Intelligence combinations. | CI pending. |
| Retention | `GET /api/data/retention?older_than_days=90` provides a read-only table/age/count preview. Only market and Mod Intelligence observations are flagged as potential candidates; alerts, Farm Research, paper transactions, research queue and crafting recipes are never candidates. | Storage/API regressions now cover counts, read-only behavior and invalid ages. No cleanup endpoint or Settings UI exists yet; exact reference preservation and explicit user confirmation remain required before deletion can be considered. |


## Settings data stewardship and sync visibility — 2027-01-02

- Retention preview: read-only, selectable 30/90/180/365-day threshold; potential candidates are limited to market and Mod Intelligence observations; protected history is visible but excluded. Verified by API/storage regression tests and Settings source-contract tests.
- Sync diagnostics: latest background snapshot status, selected league, per-category counts and errors, snapshot timestamp, inserted/duplicate counts and research-queue updates. Partial syncs are visibly distinguished from complete syncs; frontend source-contract coverage added.
- Remaining acceptance: launch the packaged Windows app, trigger/await a real sync, confirm category diagnostics update, and verify partial provider failure is clearly surfaced. Destructive cleanup is not implemented.


## Restore migration and retention reference safety — 2027-01-02

| Area | Implemented behavior | Verification / remaining |
|---|---|---|
| Backup restore migration | API-level restore test uses a schema-v3 backup, checks migration to schema v5, and verifies player-profile and market-observation preservation plus recreation of the Farm Research table. | Workflow `53317694329`: 334 Python tests passed at 88% coverage, all quality checks passed. Windows package job for the exact latest commit is pending; manual restore on the installed app remains open. |
| Retention reference audit | Read-only preview counts old market observations referenced by alert events and excludes those rows from the eligible count. All Mod Intelligence observations remain protected. | API regression covers an old alert-linked observation. No deletion endpoint exists; full cleanup safeguards and manual acceptance remain open. |
| Arbitrage / forecast boundary | Scanner, Currency Pulse and Exchange Matrix remain evidence-based research signals. Exchange Matrix uses one-sided aggregate listing snapshots and marks rates non-executable; Market Regime is descriptive, not a forward forecast. | No executable arbitrage or predictive profit claim is made. A defensible forecast remains open until data supports it; manual completed-trade and live depth evidence are not inferred. |


## Historical price scenario integration — 2027-01-02

- API integration coverage exercises persisted observations and verifies source/price-kind/league isolation, query validation and empty history.
- Dashboard contract coverage verifies that the Market Regime view loads and renders scenario data and an honest no-history state.
- Workflow `53320975154`: 342 Python tests passed at 88% coverage. The app implementation shipped in v0.1.108; test-only follow-up correctly skipped a redundant release.
- Remaining acceptance: inspect live data coverage and interpretation in the packaged app.


## Verified — portfolio/risk/FX and packaged Windows smoke (workflow 53323549166)

- Added cross-workspace API coverage for the paper wallet, active-league FX, completed-trade market marks, risk warnings, Standard → Hardcore isolation and separation from the real stash profile.
- Added schema-v4 → v5 migration regression preserving player profile, settings, market history and paper transaction history while applying safe defaults to new columns.
- Added a packaged native EXE smoke mode and CI execution of the built Windows application. The test starts the API without WebView2, checks health, shuts down cleanly and verifies the SQLite database was initialized.
- Workflow `53323549166`: **347 Python tests passed**, **88% coverage**, Ruff, frontend behavior/syntax, dependency audit and Python distribution validation passed.
- Windows build, native API smoke, portable/installer assembly, previous-version installation, in-place upgrade, uninstall and user-data preservation all passed. Release **v0.1.110** is published.
- Still requires interactive acceptance on the user's Windows session: actual notifications/audio/click-through while minimized, live feed diagnostics and one real backup/restore walkthrough.
