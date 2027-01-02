# Product Roadmap & Requirements — PoE 2 Market Terminal

Last updated: 2027-01-02

This is the central product and engineering backlog. It records the implemented baseline, known limitations, requested features, open decisions, dependencies, and acceptance criteria. Planned items are not implemented merely because they appear here.

## 1. Product goal and principles

Build a local-first Windows desktop market-intelligence and paper-trading tool for Path of Exile 2. Help the player compare prices, identify potentially underpriced items, understand mod combinations, manage a simulated portfolio, and receive timely alerts.

- No automatic purchases or trade execution. All trading actions remain manual.
- Do not evade rate limits, disguise automated requests, or depend on undocumented trade endpoints.
- Distinguish asking listings, completed trades, and estimates everywhere.
- Show source, timestamp, league, quote currency, and freshness for prices.
- Never invent missing prices or treat a listing as a completed sale.
- Keep the real stash separate from the simulated paper wallet.
- Risk controls must be configurable, transparent, and enforced server-side.

## 1.1 Product north star — Hideout Warrior Trading Intelligence

The product is being built for a **Hideout Warrior** playstyle: the player stays in the hideout and earns currency through informed buying, selling, currency conversion, item flipping and (where the economics support it) deciding what content is worth farming or crafting. The terminal should turn market data into ranked, explainable decisions rather than merely displaying prices.

Core decision types:
- **BUY CANDIDATE** — a verified or sufficiently supported price is below a defensible market baseline, with freshness, liquidity/sample quality and downside clearly shown.
- **SELL CANDIDATE** — an owned or watched item is unusually expensive relative to its baseline, or a supported trend suggests a favourable exit. Never imply that a listing guarantees a sale.
- **EXCHANGE CANDIDATE** — a currency conversion or rotation appears favourable after normalizing both sides into a common unit. Without executable bid/ask depth, this is an indicative spread, not guaranteed arbitrage.
- **WATCH** — price momentum, volatility, demand proxy or data quality is changing, but the evidence is not strong enough to recommend action.
- **FARM / CRAFT RESEARCH** — market demand and observed rewards suggest a content or crafting strategy is worth investigating. A profit forecast is allowed only when costs, yields/probabilities and realizable sale values have defensible evidence.

Every surfaced signal must explain: what changed, compared with which baseline, source and observation time, league, price kind, quote currency, sample count, freshness, confidence, key assumptions and what would invalidate the signal. Missing data stays unavailable. Signals are research leads, not automatic trades or guarantees.

### Intelligence layers
1. **Market ingestion:** documented public feeds and user-verified/imported observations, with conservative cadence and source attribution.
2. **Normalization and history:** comparable league/item/price-kind series, currency cross-rates, freshness, outlier handling and persisted snapshots.
3. **Market regime:** trend, momentum, volatility, breadth and unusual activity, with minimum sample requirements.
4. **Opportunity engine:** item underpricing, currency rotation, sell timing, exact base + mod + tier valuation, and later imported-listing ranking.
5. **Profit model:** fees/costs, currency conversion, liquidity, sale-time proxy, capital lock-up, risk and net margin — only where inputs are supported.
6. **Action cockpit:** ranked candidates, watchlists, precise alerts, paper-trading validation and a clear manual next step.

### Hard data boundaries
- The documented poe.ninja economy feed supplies aggregate exchange snapshots across 15 documented PoE 2 categories (including Fragments and Breach/Catalysts), plus supported unique/tablet snapshots. It does not provide a complete live order book for rare items or exact Waystone/mod combinations.
- The current official trade workflow is user-initiated and manually reviewed. Do not promise instant live sniping or silently poll the trade site.
- Listing prices, completed trades and estimates remain separate. Aggregate snapshots cannot prove executable arbitrage or sale proceeds.
- Farm profitability requires credible yield/drop probabilities, input costs and realizable sale values. Until those exist, show demand/trend evidence and label the farm idea as research-only. The first Farm Research increment now calculates manually recorded run samples, while withholding net results for unpriced non-zero rewards and never extrapolating drop odds.
- No automatic purchases, sales, crafting, rate-limit evasion, undocumented endpoints or hidden request rotation.

## 1.2 Signal quality contract

A candidate is not ranked by percentage deviation alone. Ranking should progressively account for:
- net margin after known costs and FX conversion;
- price freshness and source reliability;
- observation count, dispersion and trend stability;
- liquidity/market activity proxies where the source exposes them;
- estimated time to sell and capital lock-up only when measurable;
- exact item base, family, tier and required modifier match;
- uncertainty and missing inputs.

If an essential input is missing, downgrade the result to WATCH / RESEARCH ONLY instead of manufacturing a profit number. The app must distinguish **market movement**, **potential opportunity**, and **verified executable trade**.

## 2. Current implemented baseline

Based on the repository README and implementation history:

### Market data and storage
- Local Python backend, web UI, and SQLite persistence.
- Supported documented poe.ninja PoE 2 economy feeds for 15 exchange categories (including Fragments and Breach/Catalysts), supported unique equipment, and supported tablet feeds.
- Background worker starts with the packaged local app; default/minimum cadence is one hour.
- Conditional ETag/Last-Modified requests, cooldown/backoff handling, worker status endpoint.
- Observations retain source, time, league, and price kind.
- Listings and completed-trade observations are distinct from estimates.
- Coverage is limited by public feeds. Rare affix listings and Waystone market combinations are not available through the supported poe.ninja economy feed.

### Item import and price check
- Clipboard item text import/parser.
- Windows companion hotkey flow: Ctrl+C in game, then Ctrl+Shift+D.
- Opens local price-check workspace and prepares an official trade search page for the selected league.
- User reviews visible offers and manually saves a verified asking-price observation.
- This is not an embedded trade-site scraper and does not automatically fetch or rank live offers.

### Mod Intelligence
- Stores whole-item base + modifier combination observations.
- Grouping includes item family and tier so unlike items do not get mixed.
- Reports median/range/sample count and available base-only comparison.
- Regex builder for in-game search.
- Tablet and Waystone parsing/category groundwork exists; complete market coverage and polished UI remain open.

### Paper trading
- Separate virtual wallet initialized once from manually entered real currency stash.
- Divine, Exalted, Chaos balances; buy/sell ledger; positions and realized/unrealized P&L.
- Currency conversions require observed exchange rates; unknown values must not silently become zero.
- Existing initial risk defaults: 15 Divine max per position, 75 Divine max invested, 25 Divine reserve, 3 Divine loss warning per position, 8 simultaneous positions. Treat these as defaults; verify actual UI/configurability before claiming otherwise.

### Scanner, app and release infrastructure
- Scanner compares latest observations with historical medians and excludes estimates.
- Local Windows app/launcher and GitHub Actions release/update infrastructure exist.
- Latest CI and packaged Windows runtime behavior must be checked before calling the current build verified.

## 3. New user requirements

### 3.1 Central Settings / game profile

Add a persisted Settings workspace with validation, defaults, and reset-to-default behavior.

Required settings:
- League: Standard, current active challenge league, and ideally a selectable list of known leagues. Clearly mark inactive/historical leagues.
- Game mode: Softcore or Hardcore.
- Configurable global price-check hotkey. Keep Ctrl+Shift+D as the proposed default unless user chooses otherwise.
- Hotkey conflict detection, invalid-combination feedback, registration status, and safe fallback. Keep Ctrl+C as the in-game copy action; do not intercept it.
- General preferences: notifications on/off, sound on/off, notification test, application launch/minimize behavior, data refresh/status, currency display, and reset settings. Only expose options that are actually implemented.

The active league/mode must be applied consistently to Price Checker, Market Explorer, scanner, watchlists, alerts, Mod Intelligence, portfolio valuation, trade-search links, and source jobs where supported. The current implementation applies the selected league to Price Checker and supported background feed refreshes. The game-mode profile is persisted and displayed; poe.ninja aggregate feeds are not mode-specific, so their observations must not be presented as Hardcore-only or Softcore-only.

Acceptance criteria:
- Settings persist across restart.
- Changing league/mode updates all relevant screens and queries.
- Historical observations retain their original league/mode; settings changes never rewrite history.
- Relevant screens show the active profile, e.g. Standard · Softcore.
- Hotkey conflicts are reported clearly and never silently disable the companion.

Confirmed behavior:
- Startup automatically selects the newest/current active challenge league; Standard remains selectable.
- A manually selected league remains active until the user changes it; do not silently rewrite historical observations.
- Softcore and Hardcore are selectable profile modes. Only apply a mode filter to sources that actually support it; label unsupported mode-specific market data clearly.

### Implementation status — Settings foundation (2026-12-31)

Implemented on `main`:
- Persisted SQLite application preferences and `GET/PUT /api/settings`.
- Startup default resolves the current active challenge league; Standard and known poe.ninja league IDs are selectable.
- Selected league is applied to Price Checker preparation and supported background economy refreshes. Current-league lookup is cached for one hour to avoid repeated league requests during UI refresh.
- Softcore/Hardcore profile selection is saved and shown in the active profile chip. Public poe.ninja aggregate feed data is not mode-specific and is labelled accordingly rather than falsely partitioned.
- Configurable Windows global price-check hotkey; Ctrl+Shift+D remains the default. Supported combinations are validated, registration conflicts are surfaced, and changing the shortcut indicates that an app restart is required.
- Notification and sound preferences are persisted independently. Actual desktop delivery and sound playback remain part of the Alerts milestone and are not claimed as active yet.

Verification:
- Quality gate and Windows packaging passed in GitHub Actions run #199; release v0.1.6 was published.
- The follow-up current-league cache change and final Ruff spacing correction are being revalidated by the next run.
- Windows package creation is verified; an installed-app interactive acceptance test on the user's PC is still outstanding.

### 3.2 Price Checker rich hover preview and comparison

Hovering an item row should open a detailed preview. Touch devices must support tap/click and keyboard users must be able to focus the row.

Preview fields, when available:
- Item name, base, rarity, item level, required level, Waystone tier.
- Full modifier list, including values/ranges.
- Item family/category, league and mode.
- Observed price, quote currency, Divine-normalized value.
- Price kind (asking listing / completed trade / estimate), source, timestamp, freshness.
- Sample count, median, minimum/maximum and confidence where supported.
- For Tablets/Waystones: exact family/type + tier + complete mod combination.

Interaction:
- Preview remains open while pointer moves into it.
- Pin an item into a comparison tray.
- Compare 2–4 items side by side: mods, tier, price, price kind, sample count, source, timestamp, differences.
- Open official trade search using active Settings.
- Never make hover the only way to access essential details.

Acceptance criteria:
- Every row opens the correct item preview.
- Values match the selected item and stored observation.
- Stale/unverified prices are visually distinct.
- Different tiers/mod combinations are never presented as equivalent.
- Unknown values are labelled unavailable, never fabricated.

### Implementation status — Price Checker inspection (2026-12-31)

First implementation slice is on `main`:
- Market observation rows open the matching preview on pointer hover, click/tap, or keyboard focus.
- Preview shows the actual stored item name/category, observed price, quote currency, Divine value when known, price kind, league, source, timestamp, and a freshness label.
- When an exact item-name match exists in Mod Intelligence, the preview adds the stored base, family, tier, exact modifiers, sample count, median/range, and source provenance.
- A side-by-side comparison tray supports up to four selected observations and compares price, type, league, source, timestamp, freshness, and exact-combo data where available.
- The preview is also accessible without hover; no missing item stats or sale prices are fabricated.

Remaining detail work:
- Parser metadata such as rarity, item level and required level is not yet persisted with each market observation, so those fields cannot be shown reliably in this first slice.
- Add a dedicated item-detail record tying clipboard parse output to verified listings, then extend the preview with those parsed fields and improve touch ergonomics.

### 3.3 Configurable Paper Portfolio and risk profiles

Move current hard-coded limits into persisted portfolio settings.

Required controls:
- Reserved capital as Divine amount and/or wallet percentage.
- Maximum total invested capital.
- Maximum position size.
- Maximum simultaneous open positions.
- Per-position loss warning and optional portfolio drawdown warning.
- Default trade currency and display currency.
- Presets: Balanced, Aggressive, Custom.
- Custom mode exposes each limit.
- Preview how changed limits affect current wallet and open positions.

Confirmed initial presets:
- Balanced: preserve current defaults as the starting point: 25 Divine reserve, 15 Divine max position, 75 Divine max invested, 8 positions, 3 Divine loss warning.
- Aggressive: provide a more permissive starting template, with every value visible and editable. Exact values must be chosen transparently in Settings rather than hidden in code.
- Custom: allow the user to edit each individual limit.
- Do not add a Conservative preset to the first release.

Safety:
- Changing limits never changes balances or transaction history.
- Warn if new limits are below current exposure; never silently liquidate positions.
- Block new trades that violate active limits and explain the exact limit.
- Loss limits are warnings only; never auto-sell.
- Unknown/stale market or FX data must remain unknown, not zero.

Confirmed behavior:
- Reserve supports either a fixed Divine amount or a percentage of total wallet value; the user selects the mode and value.
- Balanced and Aggressive presets are available, followed by Custom per-field overrides.
- Keep the existing per-position loss warning as a warning only; never auto-sell.
- Settings are scoped to the active paper portfolio. If league/mode-specific portfolios are introduced later, make their risk scope explicit.

### Implementation status — Portfolio risk settings (2026-12-31)

Implemented on `main`:
- Persisted risk settings and `GET/PUT /api/paper/risk-settings`.
- Balanced and Aggressive presets plus Custom; all individual limits remain editable.
- Balanced baseline: 25 DIV fixed reserve, 15 DIV max position, 75 DIV max invested, 3 DIV per-position loss warning, 8 open positions.
- Aggressive starting template: 10% reserve, 25 DIV max position, 90 DIV max invested, 5 DIV loss warning, 12 open positions. Values are visible and editable.
- Reserve supports fixed Divine amount or percentage of total portfolio value at cost (cash plus deployed cost basis).
- Backend enforces max position, max invested, max open positions and protected reserve before every buy. Sell operations remain available.
- Lowering limits does not mutate balances or the transaction ledger; existing over-limit exposure and reserve shortfalls are surfaced as warnings.
- Loss thresholds are warnings only. No automatic sell behavior exists.

Verification:
- New API/storage tests cover custom settings, percentage reserve, per-position rejection and reserve-shortfall warnings.
- Quality gate includes Ruff, frontend JavaScript syntax validation, pytest, dependency audit and Python package validation.

### 3.4 Automated Tablet and Waystone combination intelligence

Goal: maintain the best available price intelligence for exact combinations without unsupported trade-site automation.

Tablets:
- Separate tablet families/types and exact mod combinations.
- Use supported poe.ninja tablet feeds where available.
- Capture supported modifiers and distinguish unique tablets from precursor/other supported categories.
- Aggregate by exact base + mods + league + applicable mode.
- Show sample count, median, range, last observed, source, and price kind.
- Detect premiums against comparable base/tablet baselines.

Waystones:
- Parse tier and exact modifiers from copied item text.
- Store tier + base + mods + league/mode as comparison key.
- Build a queue of interesting, unpriced, or stale combinations.
- Generate official trade search URL / prepared user-driven search.
- User reviews visible offers and saves verified listing observations.
- Do not claim automatic Waystone market coverage unless a documented, permitted source becomes available.

Internal research queue:
- Prioritize stale, watched, high-interest, and previously valuable combinations.
- Deduplicate identical tasks; avoid repeating checks when data has not changed.
- Track queued / ready for user review / observed / stale / failed states.
- Show queue count, last work, next work, and priority reason.
- Supported feed sync uses documented/conservative cadence; no request-rate evasion.
- Obey 429 Retry-After and backoff. Keep source concurrency low.
- Separate background public-feed refresh from user-triggered official trade search.

Acceptance criteria:
- Tier 15 never aggregates with Tier 10.
- Different mod combinations stay separate unless explicit similarity mode is selected.
- Rankings show sample count and freshness.
- No automated undocumented trade endpoint requests.
- User can open prepared search and confirm/save an observation.

Confirmed ranking principle:
- Rank by economic value and expected crafting/flip profit, not highest raw listing price.
- Exact family/base + tier + full modifier combination is the comparison key.
- Display acquisition cost, craft cost, expected realizable sale value, data confidence and downside risk where the evidence supports them.
- Use explicit minimum-sample/confidence labels; do not present low-sample rankings as reliable.

### Implementation status — Tablet/Waystone market intelligence (2026-12-31)

Implemented:
- Tablet and Waystone family/tier are preserved as part of exact modifier-combination observations.
- Mod Lab and the market item preview display family and tier; unlike tiers remain separate.
- Combo summaries include the associated item name so exact modifier data can be attached to a Price Checker preview.
- Rankings sort by observed premium over a comparable base-only record rather than raw median listing price. Comparisons require matching base, league, price type, currency, family and tier.
- The UI explicitly distinguishes observed premium from expected profit; no profit forecast is claimed without acquisition, crafting and realizable-sale assumptions.

Still required:
- Internal research queue with stale/unpriced/interesting exact combinations and user-triggered official trade searches.
- More robust minimum-sample/freshness ranking labels and source provenance on every combo.
- Do not automate unsupported Waystone or rare-item trade-site queries.

### Implementation status — Tablet/Waystone research queue (2026-12-31)

Implemented on `main`:
- Exact family + base + tier + modifier combinations can be queued from Mod Lab.
- Queue tasks are deduplicated by family/base/tier/league/mod set; higher priority is retained.
- Tasks support queued, ready-for-review, observed, stale and failed states, plus priority and notes.
- The UI can copy the exact search details and open the official league search page for manual filtering.
- No background official trade-site query is sent; the user reviews and records any observed listing.

Remaining:
- Add watchlist-driven suggestions for exact Tablet/Waystone targets that have no stored market observations.
- Generate fully prefilled official trade filters only if a documented and permitted query format is available.
- Connect queue review to verified listing observations and freshness state.

### Implementation status — Price Alerts (2027-01-01)

First durable alert slice implemented on `main`:
- Alert rules persist in SQLite and can be created, paused, resumed and deleted.
- Matching uses a case-insensitive item-name fragment, exact league, selected price kind and a Divine-normalized target.
- Only newly inserted, fresh observations with a known Divine value can trigger. Estimates, unsupported/unpriced currencies, other leagues and stale observations are ignored.
- An alert fires once while its condition remains true. It re-arms only after a later eligible observation rises above the target.
- Optional expiry is persisted and expired rules are disabled; event history is durable and can be marked read.
- The Alerts workspace shows active rules, armed/triggered/paused state, expiry, unread count and source-attributed hit history.
- The UI checks local alert history while the terminal is running. Browser desktop notifications require permission; the optional sound is a short local tone. No notification is promised when the app is fully closed, and native Windows toast behavior still needs packaged-app validation.

Known limitations / next slices:
- Matching supports item-name fragment and league plus optional exact base, family, tier and modifier-set filters (`contains` or `exact`). Missing metadata does not satisfy strict filters.
- Targets are entered in Divine. Non-Divine observations only qualify when the stored record already has a trusted Divine normalization; no FX is guessed.
- Browser notification and sound behavior must be tested on the packaged Windows app, including minimized state. Closed-app delivery is not supported or promised.
- Add end-to-end API/UI tests and validate expiry/re-arm edge cases against the packaged app.

### Implementation status — Exact item alert matching (2027-01-01)

Implemented on `main`:
- Alert rules can optionally match exact base, item family, tier and required modifier text.
- Modifier matching supports all-required-modifiers (`contains`) or exact modifier-set mode.
- Missing metadata never satisfies a strict filter; existing alerts remain compatible through SQLite column migrations.
- The clipboard price-check flow carries parsed family, tier and modifier metadata into verified observations where available.
- Unit tests cover exact base/family/tier/modifier behavior.

### Implementation status — Opportunity Engine v1 (2027-01-01)

Implemented on `main`:
- Scanner candidates are grouped by exact item identity, including base, family, tier and modifier set, as well as league and price kind.
- Each candidate exposes historical median, Divine gap, deviation, sample count, median absolute deviation, observation age and source.
- An explainable 0–100 evidence-quality score uses sample depth, freshness, historical price stability and reported volume where the source exposes it.
- Candidate labels are BUY WATCH, SELL WATCH or WATCH. These are review priorities, not executable trading instructions or profit forecasts.
- Reported exchange volume is displayed as an activity hint only; it is not treated as order-book depth.
- Estimates and unknown Divine values remain excluded. No arbitrage or net-profit claim is made from aggregate snapshots.

Still required:
- Validate scoring against real stored observations and user feedback; tune thresholds only from evidence.
- Add a dedicated Opportunity Engine workspace with watchlists, candidate filters and one-click manual Price Checker handoff.
- Add net-margin calculations only when both acquisition and realizable sale values plus costs are supported.
- Live underpriced listing discovery remains dependent on a permitted, documented listing source or manual user-verified observations.

### 3.5 Price Alerts / Sniping Watch

Let the user define a target price and receive a notification when a matching item is observed at or below it.

Alert configuration:
- Item/base name and optional rarity.
- Exact mods or selected required mods; optional regex/search expression.
- Waystone tier and Tablet family/type.
- League and Softcore/Hardcore profile.
- Target price and currency (Divine, Exalted, Chaos with observed FX conversion).
- Trigger at/below target; optional percentage below median.
- Minimum sample/confidence and maximum data age.
- Expiry, pause/resume, duplicate suppression, re-arm behavior.
- Per-alert sound/notification preference, test notification, alert history.

Channels:
- In-app notification center.
- Windows desktop notification.
- Optional sound with mute/volume/test control.
- Optional future email/other channels only after explicit configuration and consent.

Reliability:
- Trigger only from a supported observation or user-verified listing matching the alert.
- Show source, observed time, price kind, league, item/mod match, freshness.
- Never promise the item is still available when notification arrives.
- A low asking price is a lead to inspect, not a guaranteed snipe or profit.
- Do not run hidden official trade searches. If no supported feed can observe a target, label alert manual-check-only or unavailable.
- Deduplicate repeated snapshots for the same unchanged condition.
- Persist alerts and notification history across restarts.

Acceptance criteria:
- Fresh matching observation triggers once.
- Same unchanged observation does not spam on every refresh.
- Paused/expired alerts never fire.
- Old observations cannot trigger a “new opportunity” alert.
- Notification click focuses the app and opens the Alerts workspace, scrolling to the matching event when present. Exact item Price Checker handoff and packaged Windows validation remain open.

Open decisions:
- Windows notifications when app is minimized or closed?
- Re-arm automatically after price rises above target?
- Default maximum data age?
- Exact mod matching or partial required-mod matching?

## 4. Additional recommended work

### Data quality
- Freshness states: fresh / aging / stale / unavailable.
- Show sample size and source coverage on estimates.
- Keep listings, completed trades, and estimates separate in storage, calculations, charts and alerts.
- Add outlier-resistant statistics and explain median/range calculations.
- Track FX conversion timestamp/source; reject stale FX where risk checks depend on it.
- Data-quality diagnostics for missing feeds, parse failures, stale categories.

### Scanner and trading economics
- Upgrade deviation scanner into candidate ranking.
- Calculate gross spread and estimated net margin only when both sides have credible source data.
- Include fees, currency conversion, liquidity/sample count, sell-time proxy, freshness.
- Distinguish “price moved” from “buy/sell opportunity”.
- Do not label a candidate arbitrage without executable bid/ask data; aggregate snapshots cannot prove arbitrage.
- Add watchlists, saved filters, and per-item history charts.

### Portfolio usability
- Performance history/equity curve.
- Separate invested/free/reserved capital, realized P&L, unrealized P&L, and unknown valuation.
- Export/import backup for SQLite user data and settings.
- Transaction correction flow with audit trail; do not silently rewrite ledger history.

### Reliability and operations
- Database migrations and backup/restore test.
- Structured logs and diagnostics export with secrets/personal paths removed.
- Worker pause/resume and manual sync.
- Safe shutdown/startup recovery for queued work.
- Tests for 429 handling, worker restart, duplicate jobs, timezone boundaries, source outages.
- Clean Windows acceptance test: install, first launch, hotkey, notifications, update and rollback.
- Document data sources, limitations, attribution, and supported league/mode coverage.

## 5. Suggested delivery order

### Milestone 0 — Verify baseline
1. Confirm latest main CI and fix failures.
2. Build and launch Windows package.
3. Verify worker cadence, status, cooldown and persistence.
4. Verify current settings/profile and paper-trading behavior against actual UI.
5. Record known-good release artifact and checksum.

### Milestone 1 — Settings foundation
1. [x] Persisted settings schema and API.
2. [x] Current challenge league default, Standard and known league selection.
3. [x] Softcore/Hardcore profile; unsupported mode-specific feed data is labelled.
4. [x] Configurable Windows hotkey and registration conflict/restart status.
5. [x] Notification/sound preferences persisted; delivery remains in Alerts milestone.

### Milestone 2 — Price Checker preview
1. [x] Observation preview on hover, keyboard focus and click/tap.
2. [x] Stored price provenance and freshness labels.
3. [x] 2–4 item comparison tray for available observation and exact-combo fields.
4. [ ] Persist clipboard parser metadata (rarity, item level, required level and all item details) with verified listings.
5. [x] Trade-search action respects the active league from Settings.

### Milestone 3 — Portfolio risk settings
1. [x] Persist risk profiles and custom values.
2. [x] Balanced/Aggressive presets and Custom; no Conservative preset in the first release.
3. [x] Enforce position, invested-capital, open-position and reserve limits server-side.
4. [x] Surface existing over-limit positions and reserve shortfalls; never auto-sell.
5. [x] Test custom settings and percentage-reserve behavior; additional FX edge cases remain on the test backlog.

### Milestone 4 — Tablet/Waystone intelligence
1. [x] Parser and family/tier/mod normalization.
2. [x] Mod Lab family/tier presentation.
3. [x] Exact-combination grouping and observed-premium ranking against comparable base.
4. [x] Internal exact-combination queue, deduplication, status workflow and manual user review.
5. [x] Supported feed scope documented; unsupported trade queries remain user-triggered.

### Milestone 5 — Price alerts
1. [x] Persist alert definitions/state.
2. [x] Match fresh eligible observations with known Divine normalization.
3. [x] Dedupe, pause/resume, re-arm after price rises and expiry.
4. [~] In-app history, browser desktop notifications (permission-based) and local sound; packaged Windows toast/minimized behavior still requires validation.
5. [~] Durable source-attributed alert history and storage tests; end-to-end UI/Windows tests remain open.

### Milestone 6 — Trading intelligence and polish
1. Scanner confidence, liquidity and net margin.
2. Charts, watchlists, exports and diagnostics.
3. Compact dashboard and accessibility.
4. Full Windows acceptance and release checklist.

## 6. Remaining product decisions

The core Settings decisions are confirmed and no longer block implementation. Remaining alert-specific details will be decided during the Windows notification test:

- Should alerts automatically re-arm after a price rises above target?
- What maximum data age should be required for a trigger?
- Should modifier matching be exact or allow selected required-modifier subsets?

The comparison tray remains 2–4 items. Unsupported official trade-site searches remain user-triggered; background scraping and rate-limit evasion are out of scope.

## 7. Definition of done

A feature is complete only when:
- Settings/data persist across restart.
- Backend validation and UI behavior agree.
- Active league/mode is applied consistently.
- Prices show source, type, timestamp and freshness.
- Missing/unsupported data is unavailable, not guessed.
- Tests cover normal, edge, restart and failure paths.
- Packaged Windows app is tested, not only development server.
- CI is green and a release artifact is produced where relevant.
- Documentation explains limitations and user workflow.

## 8. Earlier immediate actions — superseded

The earlier generic action list has been superseded by the Hideout Warrior implementation order in Section 11. Do not use this section to determine the current next task. The current delivery status, completed work and next step are maintained in Sections 11–13.

---
This roadmap is the working source of truth. Update status as code and tests are completed; never mark planned features complete without verified implementation.


## 9. Confirmed user decisions (2026-12-31)

These decisions supersede the corresponding open questions above:

- **League default:** automatically select the newest/current active challenge league on startup. Standard remains selectable. The user can change league in Settings. The active league selection must be visible and consistently applied.
- **Game mode:** support both Softcore and Hardcore. Proposed default is Softcore; confirm only if a later UX decision requires it.
- **Portfolio reserve:** support both a fixed Divine amount and a percentage of wallet value. The user chooses the mode/value.
- **Risk profiles:** provide Balanced and Aggressive presets, plus Custom values. Do not force a Conservative preset into the first version. Balanced/Aggressive are starting templates; every limit can be individually edited. Preserve existing baseline values as the initial Balanced starting point unless the user changes them: 25 Divine reserve, 15 Divine max position, 75 Divine max invested, 8 open positions, and 3 Divine per-position loss warning.
- **Price alert sound:** notification behavior and sound implementation still need to be evaluated on Windows. Do not assume a particular system sound or promise alerts while the app is fully closed until tested. Provide a test action and independent notification/sound toggles when implemented.
- **Tablet/Waystone ranking:** prioritize economic value and expected crafting/flip profit, not simply the highest raw market price. The key use case is deciding whether it is worth buying/crafting a batch of white items into rare/yellow items in the hope of rolling valuable modifiers.

## 10. New feature: Crafting EV / batch profitability calculator for Tablets and Waystones

This is a distinct, high-priority capability within Tablet/Waystone Intelligence. The user wants to answer: “If I fill my inventory with these bases, craft them from white to yellow, and aim for valuable modifier combinations, what will the batch cost and what profit can I realistically expect?”

### Implementation status — Crafting EV calculator (2026-12-31)

First functional version implemented:
- `POST /api/crafting/ev` calculates batch cost, expected realizable sale value, expected net profit per item/batch, ROI, loss probability, target-profit probability, valuable-hit probability/count, break-even hit chance, and downside/upside outcomes.
- User specifies exact item family, base, tier, batch size, acquisition cost, crafting cost, outcome labels, probabilities, expected realizable sale prices and valuable-hit flags.
- Probability inputs must total 100%. The result identifies the probability source and warns that listings are asking prices, not guaranteed sale proceeds.
- Manual inventory fill helper computes batch size from user-entered free slots and item dimensions; the user can override quantity.
- Strategies can be saved, loaded, updated by name, deleted and compared side by side (2–4).
- This first version intentionally uses user-supplied probability and sale-price assumptions. It does not invent PoE 2 modifier weights, affix eligibility or official crafting odds, and it performs no automatic crafting or trading.

Verified increment — Mod Intelligence market context (workflow #533; quality gate and Windows release v0.1.51 passed):
- `CraftingEVRequest.target_mods` identifies an exact target modifier set without parsing ambiguous free text.
- `POST /api/crafting/ev` returns fresh, league-scoped observations for the exact base + family + tier + modifier combination.
- Asking listings and completed trades remain separate, quote currencies remain separate, and stale/future/estimate observations are excluded.
- Same-kind base-only observations provide a comparison premium only when a comparable base observation exists.
- Market observations are reference context only; they do not populate expected sale prices, crafting probabilities, or alter EV calculations.
- Regression test: `test_crafting_ev_market_context_is_exact_fresh_league_and_price_kind_scoped`.

Remaining:
- Reliable mechanics/empirical probability source and exact affix eligibility/joint probability model. The frontend now exposes the backend's full 2–10 mutually exclusive outcome capacity; saved strategies preserve all outcomes.
- [x] Frontend exact-mod input, saved-strategy persistence, and separate listing/completed-trade market-context display; regression assertion added to `test_ui.py` (CI verification pending).


### User workflow
1. Select item family/type (Waystone or Tablet), tier/base, league, and game mode.
2. Enter or select the white/base item acquisition price.
3. Choose crafting path/upgrade method (for example white-to-rare/yellow) and enter all relevant currency/material costs per attempt.
4. Set batch size, including a convenient “inventory full” quantity. Inventory capacity must be configurable or derived from verified item dimensions and available inventory space; do not hardcode a universal count.
5. Define desirable modifier outcomes / target combinations, including minimum acceptable tiers or value ranges where applicable.
6. Review the probability assumptions and data source before calculating.
7. Calculate batch spend, expected outcomes, expected resale value, expected net profit, ROI, break-even threshold, and downside scenarios.

### Required calculation model
- Total input cost = base item cost × batch size + crafting materials/currency × attempts + any other explicitly entered costs.
- Model the probability of rolling each target modifier and relevant tier only when supported by reliable game-mechanics data or a clearly labelled empirical sample.
- Account for modifier eligibility, item level/tier restrictions, affix group/exclusion rules, number of affixes, and any crafting-step sequence that changes the outcome probabilities.
- Do not multiply independent probabilities if modifier rolls are not independent. Where exact joint probabilities are unavailable, label the estimate as approximate and show assumptions.
- For each outcome class, combine probability with a price estimate for that exact base + tier + modifier combination, keeping listings, completed trades, and estimates distinct.
- Expected batch revenue = sum(probability of each outcome × expected realizable sale value) × batch size, with unsold/low-value outcomes represented explicitly.
- Expected net profit = expected revenue − total input/crafting cost − user-configured sale/transaction cost assumptions (if applicable).
- Show expected value alongside a distribution/range of outcomes; do not imply the average result is guaranteed.
- Show probability of loss, probability of reaching a target profit, break-even success rate, expected number of valuable hits, and expected profit per item/batch.
- Allow sensitivity analysis for base price, craft cost, target modifier prices, and probability assumptions.
- Show the source, timestamp, sample count, and confidence for every price input and probability input.

### Data and UX requirements
- Provide a “Fill inventory” helper, but let the user override batch quantity.
- Support saved crafting recipes/strategies and compare multiple recipes side by side.
- Let users define “good outcome” tiers and mod combinations; show which combinations drive most of the expected value.
- Separate market value from expected realizable sale value. Listing prices alone must not be presented as guaranteed sale proceeds.
- Provide low/base/high scenarios and a clear warning when the data sample is too small.
- If official crafting odds, modifier weights, or joint probabilities are unknown, do not invent them. Allow user-entered assumptions and empirical observations, label them clearly, and show uncertainty. If probabilities cannot be estimated responsibly, provide a cost and outcome calculator without claiming an EV/profit forecast.
- Keep this as analysis only: never craft, buy, or sell automatically.

### Acceptance criteria
- A user can calculate the cost of a full configurable batch of selected Waystones/Tablets.
- The calculation shows all cost components and quantity assumptions.
- Exact tier + modifier combinations map to their own price observations; no pooling across unlike tiers or mods.
- Probability assumptions are visible and traceable; unknown odds are never fabricated.
- Results show expected net profit, ROI, break-even, probability of loss, and downside/base/upside outcomes when sufficient data exists.
- Changing one cost, probability, or market price updates the calculation consistently.
- Tests cover zero/unknown probabilities, missing price data, low sample sizes, mutually exclusive affixes, and batch-size changes.

## 11. Hideout Warrior implementation status — 2027-01-01

The following milestones are implemented on `main` and included in release `v0.1.26`:

1. [x] Currency Pulse — historical trend, median deviation, short-term momentum and confidence from stored currency/exchange snapshots.
2. [x] Currency Exchange Matrix — comparable pairwise cross-rates, source/league/quote-currency isolation, freshness and explicit non-executable caveats.
3. [x] Exact item alerts — optional exact base, family, tier and modifier matching; contains/all-required and exact-set modes; backward-compatible SQLite migration.
4. [x] Opportunity Engine v1 — exact-identity grouping, historical baseline, evidence-quality score, confidence and cautious BUY WATCH / SELL WATCH / WATCH labels.

### Release verification — v0.1.26

- GitHub Actions run #366 completed successfully on 2027-01-01.
- Quality gate passed: dependency consistency, Ruff style, frontend JavaScript syntax, tests with coverage, dependency vulnerability audit, Python distributions and metadata validation.
- Windows package and launcher/update packages built successfully.
- Release `v0.1.26` was published with:
  - `poe2-market-terminal-win-x64.zip`
  - `poe2-market-terminal-win-x64.zip.sha256`
  - `PoE2MarketTerminal-Setup-win-x64.zip`
- Workflow: https://github.com/OPuder/PoE-2-Market-Terminal/actions/runs/53071386375
- Release: https://github.com/OPuder/PoE-2-Market-Terminal/releases/tag/v0.1.26
- Installed-app interactive acceptance testing on the user's Windows machine remains outstanding.

### Signal interpretation and hard limitations

- Currency Pulse is a historical movement signal in the feed's native quote currency, not an executable buy/sell quote.
- Exchange Matrix cross-rates are derived from aggregate listing snapshots. They are not fillable routes and do not prove arbitrage.
- Opportunity Engine's 0–100 score measures evidence quality, not probability of profit.
- Reported volume is an activity hint, not executable order-book depth.
- Historical price gaps are not expected net profit. Do not rank a trade as profitable without defensible acquisition and realizable sale values plus known costs.
- No automatic purchases, sales, crafting, undocumented trade endpoints, or hidden request rotation.

## 12. Next delivery sequence — Market Regime to Hideout Warrior cockpit

1. [x] **Market Regime Dashboard v1** — compact dedicated workspace with tracked-market breadth, up/down/flat counts, category median movement, volatility, sample depth and age; uses stored observations only and isolates source, league and quote currency. Remaining: validate against real stored observations and refine thresholds.
2. [x] **Currency and item watchlists** — persistent user-selected targets, absolute Divine target and optional additional discount vs a 7-day same-kind median (minimum three comparable observations); clear native quote, Divine conversion, source and freshness. Reuses existing alert infrastructure and does not add polling.
3. [x] **Opportunity workspace** — dedicated ranked view combining Opportunity Engine, Currency Pulse and Exchange Matrix; signal-family filters, evidence explanations and one-click manual Price Checker navigation. Uses existing stored API results and adds no polling loop.
4. [x] **Fee-aware profit calculator** — buy cost, sale value, currency conversion, fees and net margin only when both sides have supported evidence; otherwise show missing inputs and research-only status. Implemented in v1 with explicit fee completeness and active-league FX.
5. [x] **Manual listing sniper workflow** — compare a user-copied offer with market history and rank it for manual review. Do not promise live trade-site scraping. Implemented with separate listing/completed-trade evidence and no automated trade-site access.
6. [ ] **Evidence-based farm/craft research** — compare input costs, observed demand, verified yield/probability assumptions and realizable sale values.
7. [ ] **Packaged Windows acceptance** — verify alerts, sound, minimized behavior, update flow and recovery on the installed application.
8. [x] **Portfolio mark-to-market integrity** — scope position valuation and currency FX to the active league and fresh observations; expose quote currency, price kind, source and age; keep unknown values unknown.

### Implemented increment — Fee-aware profit calculator v1 (CI verification pending)

- Added `POST /api/profit/calculate` and a dedicated calculator inside the Opportunity Cockpit.
- Buy and sale prices can use Divine, Exalted or Chaos. Non-Divine conversions use the local store's fresh-rate policy (maximum 24 hours); missing rates return an explicit unavailable result rather than a guessed conversion.
- Gross profit is available independently. Net profit remains null until both fee fields are explicitly supplied; entering zero is the user's explicit no-fee assumption.
- Percentage and fixed per-item fees are user inputs only. No undocumented or unverified in-game fee schedule is embedded.
- Sale evidence is labelled as completed-trade reference, active listing or manual estimate. Listing prices are explicitly not guaranteed sale proceeds.
- Added calculation, validation, FX-missing, fee-missing, break-even, API and UI-contract regression tests. Workflow `53205497447` passed 312 Python tests at 87% coverage.

### Verified increment — Opportunity cockpit implementation (workflow 53205497447 / release v0.1.94)

- Added a dedicated Opportunity Cockpit view with a ranked research queue across item scanner signals, non-neutral Currency Pulse candidates and indicative Exchange Matrix pairs.
- Added signal-family filters and KPI counts; candidates retain source, price kind, quote currency, sample count, confidence, timestamp/age and available baseline context.
- Scanner estimates are rejected at the composition boundary; neutral currency signals and invalid/non-positive exchange rates are omitted.
- Manual handoffs navigate to Market Explorer or the in-game Price Checker; the Price Checker still requires actual copied item text and no trade-site request is automated.
- No new API polling, backend endpoint, or data source was added. Existing refresh and scanner endpoints are reused.
- Regression tests: deterministic `buildOpportunityFeed` Node tests cover family composition, estimate/neutral/invalid-rate exclusion, source provenance, unique source identities, filtering and evidence-based sorting. Workflow `53205497447` passed 312 Python tests at 87% coverage.

### Verified increment — Portfolio mark-to-market scope (workflow #540 quality gate)

- Position marks require fresh listing/completed-trade observations from the active league (36-hour maximum age; 5-minute future tolerance).
- Estimates, other leagues, stale records and implausibly future-dated records cannot value an open position.
- Position API and UI expose quote currency, price kind, source, league, timestamp and observation age.
- Regression test: `test_paper_position_mark_uses_only_fresh_active_league_observations`.
- Quality gate #540 passed 218 Python tests at 86% coverage; Windows packaging/release job pending.

### Market Regime Dashboard — acceptance criteria

- [x] Use stored observations only; no new polling loop or increase in public API request volume.
- [x] Provide a compact dedicated view with summary KPIs, breadth bar, category cards and a concise largest-movements table.
- [x] Keep league, source, price kind and quote currency isolated within each comparable price series.
- [x] Add deterministic unit tests for rising/falling/mixed markets, insufficient history, stale observations and source/league/quote-currency separation.
- Use stored observations only; do not add a new polling loop or increase public API request volume.
- Keep league, source, price kind and quote currency isolated where comparisons require it.
- Show trend/momentum and volatility only when the minimum history requirement is met.
- Show category breadth as the share of sufficiently sampled tracked assets moving up/down, with the denominator visible.
- Expose sample count, data age and source coverage; label thin or stale coverage as insufficient.
- Never treat aggregate listing movement as completed-trade demand, executable liquidity or guaranteed profit.
- Add deterministic unit and API tests for rising/falling/mixed markets, insufficient history, stale observations, source/league separation and quote-currency isolation.
- Update this roadmap with the actual implementation commit and CI/release result after delivery.



## 13. Windows native desktop delivery — 2027-01-01

Priority: deliver Windows without a terminal or manually opened browser, with both a portable package and a conventional installer.

Implementation added to the release pipeline:
- Native Windows desktop shell using pywebview/WebView2 around the existing FastAPI application.
- Hidden-window PyInstaller builds for the application and updater.
- Portable ZIP containing the launcher and replaceable app payload.
- Per-user Inno Setup installer with Start Menu/Desktop shortcuts and uninstall registration.
- Existing SHA-256 verified update payload retained; SQLite remains in Local AppData.

Acceptance criteria:
- [ ] Native desktop window starts the local API and opens the existing UI without a terminal or browser.
- [ ] Portable ZIP launches from an extracted writable folder without installation.
- [ ] Installer EXE installs per-user, creates shortcuts, and can be uninstalled.
- [ ] Both launch paths check and apply verified app updates.
- [ ] GitHub release publishes installer EXE, portable ZIP, and updater payload only after quality and Windows packaging succeed.
- [ ] Windows build and package smoke checks pass; interactive acceptance on the user's PC remains a final check.

## 14. Mandatory quality and regression testing policy — 2027-01-01

**This policy is permanent and applies to every existing feature, every new feature, every bug fix, every refactor, and every release. It must be read before implementation and updated as the test suite evolves. A feature is not complete merely because its code works in isolation or the build is green.**

### Non-negotiable development rules

1. **Tests are part of the feature, not follow-up work.** Every new feature or behavior change must add or update automated tests in the same change.
2. **Test existing behavior before changing it.** When fixing a bug, first add a regression test that reproduces the failure (or document why it cannot be automated and add the strongest feasible substitute). The test must fail before the fix and pass after it.
3. **Test feature interactions.** Whenever a feature reads, writes, triggers, displays, configures, or otherwise depends on another feature, add integration tests across that boundary. Do not test only isolated functions.
4. **Protect old functionality.** Changes to shared models, storage, settings, API contracts, event flows, background workers, UI state, packaging, or update logic require regression tests for all affected consumers.
5. **Test failure and edge paths.** Include invalid input, missing/unknown data, empty results, stale data, boundary values, persistence/restart, duplicate actions, timeouts/source failures, and recovery where relevant.
6. **No silent test weakening.** Do not delete, skip, loosen, or rewrite an assertion merely to make CI green. Any justified change to expected behavior must be documented and reviewed against the product requirements.
7. **No release on a red or incomplete gate.** A release/tag must only be created after all required checks and packaging jobs succeed. Failed, cancelled, skipped-required, or inconclusive checks must not publish a release.
8. **Roadmap discipline.** Add acceptance criteria and a test plan to each roadmap feature before or alongside implementation. Record test files/suites, integration boundaries, CI result/run, and remaining manual acceptance checks when marking work complete.
9. **No claim of zero bugs.** Passing tests reduce regression risk but cannot prove the absence of every defect. State exactly what was tested and what still requires real Windows/game/user acceptance.

### Required test layers

- **Unit tests:** deterministic business logic, parsers, normalization, calculations, matching, scoring, validation and state transitions.
- **API/contract tests:** endpoint success and failure responses, schemas, status codes, validation, authentication/security boundaries if applicable, and compatibility with callers.
- **Storage/migration tests:** SQLite reads/writes, constraints, migrations from prior released schemas, transaction integrity, restart persistence and backup/restore where applicable.
- **Integration tests:** every meaningful interaction between backend services, storage, workers, settings, alerts, scanner, portfolio, market data, clipboard parser, Price Checker, and UI/API contracts.
- **Frontend tests:** rendering/state transitions, user actions, empty/loading/error states, keyboard/accessibility behavior and API failure handling. Prefer executable automated tests over syntax-only checks.
- **End-to-end tests:** critical user journeys across the real application boundary, including first launch, settings, price check, portfolio operations, alerts, data refresh, and update/recovery flows where feasible.
- **Packaged Windows tests:** smoke-test the actual built installer and portable artifact, not only the development server. Verify launch without a terminal, backend readiness, UI availability, data path, clean shutdown, update payload and preserved user data.
- **Game/clipboard companion tests:** parser fixtures from representative copied PoE 2 items, malformed/partial clipboard content, hotkey registration/conflicts, handoff to the local Price Checker, league selection and trade-search preparation. Manual in-game acceptance remains required where the game itself cannot be automated reliably.

### Mandatory change workflow

For every change:
1. Read this policy and the relevant roadmap section.
2. Identify affected features and all consumers/dependencies.
3. Add/update unit tests and interaction/regression tests before or with the implementation.
4. Run targeted tests, then the complete required local/CI suite.
5. Review coverage gaps and ensure no tests were skipped unexpectedly.
6. Build and smoke-test relevant packages; run Windows-specific checks for desktop, launcher, hotkey, updater or installer changes.
7. Update the roadmap with implementation status, exact test coverage added, CI run/result, and outstanding manual checks.
8. Publish only after every required quality gate passes.

### Required CI quality gates

The main-branch release workflow must enforce, as applicable:
- dependency/lockfile consistency and formatting/lint;
- Python unit, API, integration, migration and regression tests;
- frontend lint/type/syntax and automated UI tests;
- coverage reporting with a tracked baseline and no unexplained regression;
- dependency/security audit;
- package/build validation;
- Windows installer and portable-package build plus smoke tests;
- release-artifact allowlist and checksum verification.

A check that is required for a changed component must not be silently skipped. If a test layer is not yet available (for example full game-driven E2E), record that gap explicitly, add the strongest automated fixture/integration substitute, and retain the manual acceptance step. Expand automation over time; do not treat a documented gap as a permanent exemption.

Keep the quality gate running for code, tests and documentation, but publish a Windows release only when the unreleased diff since the latest published stable release contains shipped application/runtime or installer inputs. This must preserve pending app changes across failed CI runs and later test-only fix commits. Documentation-only, test-only and CI-only changes after an already published app commit must never consume a product version.

### Current rollout — audit and expand existing coverage

- [ ] Inventory every existing feature, API route, worker, parser, storage model/migration, frontend workspace and Windows component.
- [ ] Map each feature to unit, API, storage, integration, UI/E2E and packaged-app tests; mark genuine gaps.
- [ ] Add regression coverage for all known failures reported in the current Windows release, prioritizing the Price Checker / in-game clipboard + hotkey workflow.
- [ ] Add cross-feature tests for settings/league propagation, market observations/scanner/opportunity engine, alerts/notifications, portfolio/FX/risk limits, Mod Intelligence and Market Regime.
- [ ] Add migration and restart/persistence tests across upgrades from supported previous releases.
- [ ] Add packaged installer and portable smoke tests, including no-terminal startup and update/data-preservation behavior.
- [ ] Establish and report coverage baseline; set enforceable thresholds after measuring the current suite, without gaming the metric.
- [ ] Keep this policy in the developer workflow and CI documentation so it is visible at implementation and release time.

### Verified increments (2027-01-01)

- [x] Scanner and Mod Intelligence APIs default to the selected active league and support explicit league overrides; workflow #486 passed the cross-feature regression test.
- [x] Worker snapshot → SQLite → scanner → Mod Intelligence → Market Regime API integration; workflow #486 passed.
- [x] Release detector tests compare all unreleased changes since the latest published stable tag; workflow #486 verified that pending app changes still trigger a release after a test-only follow-up commit.
- [x] SQLite close/reopen preservation across player stash, app settings/hotkey, risk settings, paper wallet/transactions, alerts/events, market/mod history, research queue and crafting recipes; workflow #486 passed (186 Python tests, 85% coverage).
- [x] Legacy price-alert schema upgrade preserves existing alert rows and linked event history, including read/unread behavior; workflow #488 passed (187 Python tests, 85% coverage).

- [x] SQLite schema versioning and upgrade on open, including refusal to open a newer unsupported schema; workflow #497 passed.
- [x] Historical v0.1.6 database migration fixture preserves profile, settings, wallet/ledger and market/mod history while creating newer tables/defaults; workflow #497 passed.
- [x] SQLite backup/restore round-trip, invalid-backup protection, API download/restore and automatic safety copy before replacement; workflow #497 passed.
- [x] Windows installer and portable packages rebuilt and smoke-tested; v0.1.45 published successfully in workflow #497 (195 Python tests, 85% coverage).
- [ ] Remaining DB acceptance: intermediate historical release schemas and an actual restore/update exercise on a user's Windows installation.

- [x] Revalidate Windows release publication after the HTTP 403 in run #471; workflow #486 successfully built, smoke-tested and published v0.1.44 with portable ZIP and installer EXE.

**Definition of release confidence:** all required automated checks pass; changed features and their interactions have regression coverage; packaged artifacts pass their smoke tests; known limitations and manual acceptance gaps are disclosed. This is the minimum bar for calling a release tested.



## 15. Test coverage inventory and regression expansion — updated 2027-01-01

### Latest verified increment — workflow #516 / release v0.1.48
- [x] Add an end-to-end worker → stored market observations → scanner opportunity → price-alert event regression test.
- [x] Improve poe.ninja HTTP/JSON diagnostics with the exact request path and query parameters; convert unexpected local sync failures into structured JSON gateway errors.
- [x] Classify poe.ninja stash-item overview values as estimates and exchange overview values as completed-trade observations; expose per-price-kind counts in sync results.
- [x] Verify 206 Python tests, 85% total coverage, Ruff/format, frontend behavior/syntax checks, dependency audit, native Windows build, portable/installer smoke tests and successful release publication in workflow #516.
- [x] Publish v0.1.48 with portable ZIP and installer EXE.
- [ ] Reproduce the user's reported live poe.ninja HTTP 500 using the newly expanded diagnostics; the provider-side root cause is not yet confirmed.
- [x] Add a 24-hour freshness window for currency FX rates; stale and implausibly future-dated quotes are excluded from paper-trade conversion and wallet valuation.
- [x] Scope paper-wallet FX conversion and profit-calculator currency rates to the active league; add Standard/Hardcore isolation regression tests.
- [x] Scope paper-wallet, paper-trade and candidate-review FX rates to the active league; regression tests cover Standard/Hardcore separation.
- [ ] Complete remaining paper-wallet/risk edge cases and cross-workspace valuation checks.
- [ ] Expand historical database migration fixtures and perform real Windows restore/update acceptance.

## 15. Test coverage inventory and regression expansion — historical audit record (2027-01-01)

The repository-wide inventory is maintained in [`docs/TEST-COVERAGE-AUDIT.md`](TEST-COVERAGE-AUDIT.md). It distinguishes test-file existence from verified behavior and records the remaining manual acceptance gates.

### Progress

- [x] Inventory production modules, frontend assets, Windows entry points, installer files, CI workflow and existing test files.
- [x] Map production areas to test suites and prioritize gaps.
- [x] Add hotkey/clipboard regression tests: normalization, Win32 key mapping, unsupported platform, successful listener registration/event/open/unregister, conflicts, Unicode clipboard and pointer-sized Win32 handles.
- [x] Fix pointer-safe Win32 clipboard signatures.
- [x] Add native desktop startup/shutdown tests: successful startup, occupied port, failed health check, missing WebView and WebView startup failure.
- [x] Expand updater tests: release metadata/download, SHA-256 mismatch, safe extraction, missing executable, rollback, no-update, fallback launch and readable error messages.
- [x] Add direct alert matcher tests, worker lifecycle/recovery/league-selection tests and worker-to-alert integration.
- [x] Add poe.ninja HTTP/cache/304/429/network/JSON/league/collection tests.
- [x] Add a legacy SQLite price-alert schema migration test.
- [x] Establish measured coverage baseline: workflow run #433, commit `080df826ab4d176309582dc9265ee87e6fcfd78f`: **167 passed, 84% total coverage**. `alerts.py` 100%, `poe_ninja.py` 86%, `worker.py` 84%.
- [x] Add a Windows CI smoke step for portable package inspection, silent install/uninstall and user-data preservation.
- [ ] Verify the hardened Windows package smoke step in CI (run #435 is pending).
- [ ] Add executable frontend behavior tests; Node syntax checks alone do not satisfy this requirement.
- [ ] Expand cross-feature tests for settings/league propagation, scanner/opportunity engine, portfolio/FX/risk, Market Regime, Mod Intelligence and crafting EV.
- [ ] Expand historical database migration/restart tests beyond the legacy price-alert schema.
- [ ] Reproduce the reported Windows release failure and perform actual in-game clipboard/hotkey acceptance. This remains a manual gate.

### Historical release and acceptance status

- Release `v0.1.34` was published from commit `34a8e85a8dba8afccc5f4f17977c8c9f1c671618` at the time of this earlier audit.
- The current verified baseline is tracked at the top of `docs/TEST-COVERAGE-AUDIT.md`; do not use the historical run #433 / #435 notes below as the current status.
- The application remains subject to the outstanding manual and integration acceptance gates listed in the latest audit.

### First audit observations

- The Price Checker parser, URL construction and API path are automated, and the listener/clipboard boundaries now have regression tests. This still does not prove that the real game clipboard and Windows hotkey behave correctly on the user's machine.
- The desktop entry point and launcher now have dedicated tests, but real packaged GUI launch and in-place update must pass the Windows smoke/acceptance steps.
- The poe.ninja client and worker now have meaningful HTTP, collection, backoff, lifecycle and alert interaction coverage. Some error branches and provider edge cases remain.
- The audit is intentionally not marked complete. Every remaining gap stays open until implemented and verified. Do not call a release fully tested while a required test gate is missing, failing, cancelled or unverified.


## Implemented increment — Manual Listing Sniper v1 (verified workflow #563 / release v0.1.59)

- Extends the existing Ingame Price Check with an explicit **Evaluate this offer** action.
- Compares the entered visible ask only with fresh (maximum 36-hour), same-league, exact item-base/family/tier/modifier, same-quote-currency observations.
- Asking-listing and completed-trade histories are summarized separately; estimates and mismatched currency/item/league observations are excluded.
- Requires at least three comparable asking listings before reporting a baseline or a potentially-underpriced verdict. The 15% threshold is a research heuristic, not a profit probability.
- No live trade-site scraping, automatic polling, purchase or sale. Evaluation is separate from saving the user-verified listing.
- Added tests for exact identity, league/mod/currency isolation, stale observations, price-kind separation, insufficient history and API behavior. Verified together with candidate review in workflow #563: 243 Python tests passed, 85% coverage, all quality checks and Windows package smoke tests passed.


## Implemented increment — unified candidate review (2027-01-01)

- [x] Add one user-triggered review endpoint joining Listing Sniper, exact Mod Intelligence evidence and the existing fee-aware Profit Calculator.
- [x] Match Mod Intelligence on league, exact base, family, tier and complete modifier set; only fresh (36-hour) listing/completed-trade observations qualify. Estimates are excluded.
- [x] Keep asking listings and completed trades separate in the review output. No mod premium is inferred when no exact fresh observation exists.
- [x] Calculate gross/net scenario from the candidate's entered buy price and user-entered expected sale price; net remains unavailable until both fee assumptions are supplied, including explicit zero.
- [x] Add direct logic and API integration tests for exact match, stale/mismatched/estimate exclusion, price-kind separation, missing history and incomplete fees.
- [x] Verify full CI quality gate and Windows package/release workflow #563; release v0.1.59 published with installer and portable ZIP.
- [ ] Interactive acceptance in the packaged Windows app remains required.


## Implemented increment — Scanner-to-candidate review handoff (2027-01-01)

- Scanner responses now retain the original quoted amount and quote currency alongside the Divine-normalized comparison value.
- Item cards in the Opportunity Cockpit and rows in the full Scanner expose **Review candidate**. The action pre-fills the existing Price Checker review with exact item base, family, tier, modifiers, league, raw asking price and currency.
- The handoff reuses the established Listing Sniper + Mod Intelligence + fee-aware Profit Calculator review; it does not create a second valuation path or silently save the listing.
- Currency and exchange signals remain outside this item review because they do not represent an exact item candidate.
- Regression tests cover preservation of raw quote values and their frontend handoff metadata. Full CI quality gate and Windows packaging passed; release v0.1.67 includes this handoff.

## Implemented increment — Item and currency watchlist foundation (2027-01-01)

- [x] Replace the non-functional Watchlist placeholder with a persisted watch workspace for item and currency targets.
- [x] Reuse the existing SQLite-backed alert/event infrastructure and existing market observations; no new polling worker, provider request or trade-site query is created.
- [x] Currency watches match only currency-category observations; item watches exclude currency-category observations. League, price kind and freshness constraints remain enforced.
- [x] Show target in Divine-equivalent units, latest matching observed price, source, timestamp, freshness, active/paused/triggered state and allow pause/resume/remove.
- [x] Add storage migration for watch type while preserving existing alerts as item watches.
- [x] Add storage regression tests for currency-vs-item isolation, persistence and invalid currency filters.
- [x] Optional historical discount threshold (7-day median, same league/category/item identity and same price kind; at least three prior comparable observations).
- [x] Preserve and display native currency quote alongside Divine conversion when available.
- [x] Re-arm a triggered percentage watch when its historical-discount condition clears, even if its absolute ceiling has not been crossed.
- [x] CI upgrade acceptance now installs the previous published Windows release over the same path, verifies new version metadata and preserves a user-data sentinel through upgrade and uninstall.
- [ ] Interactive acceptance on a real user Windows desktop (launch, notifications, minimized behavior and recovery) remains follow-up work.
- [x] CI quality gate and Windows installer/portable packaging passed; release v0.1.67 includes the watchlist foundation.

### Implemented settings foundation (2027-01-01)

- [x] Add persisted Guided / Pro interface preference. Guided keeps explanations and next steps; Pro is intended for a compact, low-guidance presentation.
- [x] Add a separately switchable league-start guide preference; it defaults on but can be disabled.
- [x] Keep both settings local-only; no AI features, cloud processing or additional market polling are involved.
- [x] Migrate existing databases to schema version 3 and test defaults, persistence and API round-trip.
- [ ] Apply Guided / Pro consistently across workspaces and implement the optional league-start guide content.

## 16. UX/UI overhaul — final roadmap workstream

Priority: **P1 after core correctness and test hardening**. This section intentionally sits at the end of the roadmap so the broad visual and interaction cleanup remains visible and is not mistaken for completed work.

The current interface has substantial usability debt. The UX pass must improve the whole application consistently, not just add isolated styling.

### Goals
- Make the terminal immediately understandable: what is happening, what is actionable, what is uncertain, and what needs user attention.
- Reduce visual clutter, unnecessary scrolling, duplicated information and dense tables that hide important decisions.
- Establish a consistent PoE2-inspired visual system for spacing, typography, color, icons, cards, tables, badges, dialogs, tooltips and responsive behavior.
- Keep the interface compact and information-dense where useful, while making primary actions and important market signals easy to scan.
- Use clear English UI copy consistently; avoid ambiguous abbreviations and unexplained technical terms.
- Make all critical workflows usable by mouse, keyboard and touch where applicable.

### Work packages
- [ ] **Information architecture:** review navigation, workspace grouping, dashboard hierarchy and cross-links; remove duplicate or hard-to-find controls.
- [ ] **Trading cockpit:** prioritize buy/sell/exchange/watch signals, expected margin, freshness, liquidity evidence, confidence and next manual action.
- [ ] **Market tables:** improve column hierarchy, sorting/filtering, sticky headers, compact density, empty states and item detail previews.
- [ ] **Scanner and alerts:** make signal quality and failure states unmistakable; distinguish verified evidence from estimates and stale data.
- [ ] **Mod Intelligence / crafting:** simplify exact base + tier + mod comparison, sample quality, price ranges and research workflow.
- [ ] **Portfolio:** clarify wallet balances, invested capital, reserve, open positions, realized/unrealized P&L and risk warnings.
- [ ] **Settings / onboarding:** group settings logically, explain effects, improve first-run setup and avoid exposing nonfunctional options.
- [ ] **Feedback and status:** consistent loading, success, partial-success, warning, error, retry and offline states; expose useful diagnostics without overwhelming the main screen.
- [ ] **Responsive and accessibility:** keyboard focus, readable contrast, scalable text, tooltips that also work on click/touch, and sensible small-window layouts.
- [ ] **Visual polish:** consistent PoE2 category iconography, spacing, surfaces, transitions and restrained use of color; avoid decorative effects that reduce readability.

### UX acceptance and test criteria
- Every workspace has a clear primary purpose and one obvious primary action.
- Common workflows can be completed without hunting through unrelated panels or excessive scrolling.
- Empty, loading, stale, partial, failed and successful states are distinct and understandable.
- Important values always retain units, source, timestamp and price-kind context.
- No estimate is visually presented as a verified listing or completed trade.
- Core journeys are covered by executable frontend tests; keyboard and responsive behavior receive documented acceptance checks.
- UX changes include before/after screenshots or a concise change log and must not regress existing API, storage or trading behavior.

### Delivery rule
Treat UX as a dedicated milestone after the core market data, persistence, scanner and portfolio workflows are reliable. Implement it workspace by workspace, keep this section as the final roadmap section, and update its checkboxes only when the corresponding UI and regression tests pass.


## Core completion phase — functional freeze before final UX (2027-01-01)

**User acceptance direction:** Finish and verify all non-visual product functionality first. The broad UX/UI overhaul is the final milestone. Only fix usability blockers before then; defer decorative redesign.

- [x] Create a feature acceptance matrix: implemented + connected, implemented but unverified on desktop, partially connected, placeholder/not connected, or broken.
- [ ] Trace every workspace action through frontend handler, API, backend, persistence/data source and rendered result; identify dead buttons and static/mock values.
- [ ] Complete portfolio/risk/FX cross-workspace behavior and dashboard values.
- [ ] Complete Crafting EV and Farm Research evidence, probability, cost and yield limitations; never invent missing data. Latest increment: outcome editor supports 2–10 scenarios, including full save/load round-trip; automated regression tests added.
- [x] Finish Guided/Pro behavior and optional league-start guide content without broad redesign.
- [~] Alert delivery foundation strengthened: native quote-safe alert messages, notification click-through to alert history, and a reusable Web Audio context. Packaged WebView2 notification/audio behavior and minimized-window acceptance remain open.
- [ ] Complete historical DB migration fixtures, backup/restore and real update/data-preservation acceptance.
- [ ] Reproduce and resolve or document the poe.ninja HTTP 500 provider failure.
- [ ] Run a full packaged Windows acceptance pass and publish a functional-candidate build.
- [ ] Only after these are closed, begin Section 16 UX/UI overhaul and collect the user's final review.


### Farm Research — next acceptance steps
- [x] Add measured sample economics for completed runs: run count, duration, entry costs, extra costs and reward quantities.
- [x] Preserve each reward valuation basis (asking listing, completed trade, manual estimate, unknown) and withhold net result when a non-zero reward is unpriced.
- [x] Persist farm sample history with edit/delete and backup/restore coverage.
- [ ] Add evidence-backed reward catalog only if a documented, reliable public source exists; do not scrape undocumented trade endpoints.
- [~] Build confidence intervals / yield forecasts only from sufficient user-recorded samples with explicit sample sizes and uncertainty; do not imply sample average is a guaranteed future result. Implemented the first evidence-safe repeated-sample summary: groups by activity + league + exact reward valuation-basis signature, excludes unpriced samples, reports mean/median/range and a 95% Student-t interval across saved batch means only when at least five fully priced batches exist. This is descriptive historical uncertainty, not a future-yield forecast. Unit, API and UI regression tests added; CI verification pending.


- Farm Research history is stored in the main SQLite database (schema v4), so existing backup/restore and safety-copy flows carry it automatically. Automated coverage verifies create/list/edit/delete, database reopen, and backup/restore preservation. A dedicated schema-v3-to-v4 upgrade fixture also verifies that existing profile and market observations survive creation of the new table.



### Farm Research repeated-sample analysis — verified workflow 53198389159 / release v0.1.87 (2027-01-01)

- Added `GET /api/farm-research/summary`, reusing the existing SQLite history without a schema migration.
- Aggregates separately by activity name, league and the exact non-zero reward-name → valuation-basis signature; it never pools different activities, leagues or price evidence types.
- Only fully priced samples with finite net-per-run values enter the statistics. Unpriced/incomplete samples remain visible in the excluded count.
- Reports the mean, median, observed min/max, sample standard deviation and number of batches/runs represented.
- Shows a 95% Student-t interval for the mean of saved batch-level net-per-run results only after at least five fully priced batches.
- The interval is explicitly not a prediction of individual future runs, a drop-rate estimate or a guaranteed outcome. No reward/drop probability is inferred.
- Added deterministic tests for interval thresholds, incomplete/non-finite samples, activity/league isolation, API persistence and frontend wiring.
- Workflow `53198389159` passed 297 Python tests at 87% coverage and published v0.1.87 after native build and portable/installer smoke tests.


- **Valuation-basis correction:** repeated-sample groups require the same reward-name → price-basis signature. Completed trades, asking listings and manual estimates cannot be pooled. The summary shows the basis for each group. Workflow `53198389159` verified the service and persisted API regressions.


### Implementation status — evidence-driven Tablet/Waystone research queue (2027-01-01)

- Background snapshot collection now reconciles saved research tasks against the exact Mod Intelligence combinations collected in that sync.
- Match identity is family + base + tier + league + complete modifier set; order/case differences do not matter.
- Fresh listing/completed-trade evidence advances queued or stale tasks to `ready_for_review`. Estimates, stale/future observations and mismatched combinations cannot advance a task.
- A ready task moves to `stale` when a subsequent complete sync no longer contains fresh matching evidence. Partial category failures do not falsely stale tasks. Explicit `observed` and `failed` states remain user-controlled.
- Queue status/notes persist across database reopen. This does not automate official trade-site searches or any trade execution; Waystone tasks remain manual where no supported feed exists.
- Worker, evidence-quality, expiry, partial-sync safety, restart-persistence and UI refresh regression tests added; workflow `53206475519` passed 314 Python tests at 87% coverage. The latest Windows v0.1.96 native build, installer/portable assembly and smoke tests passed in workflow `53206812668`.


### Verified increment — Source-consistent market signal pipeline (2027-01-01)

- **Currency Pulse:** historical momentum is now calculated independently per item, exchange type, quote currency, league and source. A source switch cannot manufacture a trend.
- **Exchange Matrix:** retains its source + league + quote-currency isolation and now explicitly rejects non-finite market prices before cross-rate generation.
- **Scanner:** baselines are isolated by exact item identity, source, league and price kind. Estimates, non-finite normalized values and observations more than five minutes in the future are excluded. Category metadata differences do not split the same exact item identity.
- **Opportunity Cockpit:** item, currency and exchange cards preserve their real source, league, price kind, quote basis, sample count, timestamp and age. Card identity includes the source and relevant league/quote dimensions.
- **Shared refresh:** Scanner is refreshed on every dashboard data cycle before rendering the cockpit, even when Overview is active. Scanner failures clear old results and surface an unavailable state instead of leaving stale candidates.
- **Validation:** workflow `53206475519` passed 314 Python tests at 87% coverage, Ruff, frontend utility tests, JavaScript syntax, dependency audit and Python distribution validation. Windows v0.1.96 is published after successful native build, portable/installer assembly and package smoke tests; interactive runtime acceptance remains open.
- **Limits remain explicit:** aggregate listing snapshots are not executable bids/asks, do not guarantee sale proceeds, and do not establish arbitrage or profit.



### Verified increment — Source-scoped Mod Intelligence valuation (2027-01-01)

- Exact combo statistics now partition by base, league, source, price kind, quote currency, family, tier and the full modifier set.
- The base-only median is taken from the same source as the target modifier combo. Asking listings from separate providers are never pooled into one premium.
- Scanner Mod Intelligence context must match the candidate's source as well as exact item identity, league, family, tier, modifier set, price kind and quote currency. No same-source match means no context is attached.
- Crafting EV returns source-specific market observations and calculates a base premium only when the matching base reference comes from the same source.
- Validation: workflow `53206475519` passed 314 Python tests at 87% coverage, Ruff, frontend checks, dependency audit and Python distribution validation. Windows v0.1.96 native build, installer/portable assembly and smoke tests passed.
- This remains market context only; it does not infer crafting probabilities or guaranteed sale proceeds.



### Verified increment — Paper portfolio FX consistency (2027-01-01)

- FX rates used for portfolio valuation and paper trades are selected from one shared source and one price basis (listing or completed trade), scoped to the active league.
- A source/basis group that cannot cover all held non-zero currencies no longer produces a seemingly complete Divine wallet value. Total cash/equity valuation remains unavailable until the evidence is coherent.
- Each newly booked paper transaction records the FX source, price kind, observation timestamp and league used at execution time. The portfolio UI displays current rate evidence and transaction-level provenance.
- SQLite schema v5 adds those columns through additive migration; legacy transaction rows remain intact and clearly lack provenance.
- Validation: workflow `53208597260` passed **316 Python tests** at **87% coverage**, Ruff, frontend checks, dependency audit and distribution validation. Windows v0.1.97 was published after native build and portable/installer smoke tests.
- Interactive Windows acceptance remains open. This block does not enable automatic trading or move real currency.

## Observation history and sync idempotency — verified increment (2027-01-02)

- Storage now exposes idempotent insert methods for market and Mod Intelligence observations. An identical serialized provider payload returns its existing row ID instead of inserting a second row; alert evaluation runs only for a newly inserted market observation.
- The worker reports actual inserted and exact-duplicate counts separately for market observations and Mod Intelligence combinations. Existing observation timestamps and distinct payloads are preserved as history; same-price observations with different timestamps are not collapsed because they can be meaningful repeated samples.
- Regression tests cover storage-level duplicate handling and repeated worker sync accounting.
- A read-only retention preview already exists at `GET /api/data/retention?older_than_days=90`. It reports row counts and age ranges for market, Mod Intelligence, alerts, Farm Research, paper transactions, research queue and crafting recipes; only market and Mod Intelligence observations are currently marked as potential retention candidates. No records are deleted.
- Added regression coverage for preview counts, read-only behavior, excluded protected tables and invalid retention ages; API contract coverage verifies the endpoint and 422 validation response.
- User-facing Settings integration and any explicit cleanup operation remain open. Before cleanup is implemented, exact alert/reference relationships and research dependencies must be protected; no automatic deletion is permitted.
- The duplicate-ingestion baseline passed workflow `53226723713` with 323 tests, 87% coverage, Ruff, frontend checks, dependency audit and distribution validation. Windows installer/portable smoke tests and release publication passed; latest release is `v0.1.101`.
- Follow-up retention-preview regression tests are now committed; their CI verification is pending.


### Verified increment — Settings retention and sync diagnostics (2027-01-02)

- Settings includes a read-only retention preview for 30, 90, 180 and 365 days. Only market and Mod Intelligence observations are identified as potential candidates; business/history tables remain protected and nothing is deleted.
- Settings now renders the latest worker snapshot with complete/partial status, league, category-level observation counts and failures, snapshot freshness, inserted/duplicate accounting for market and Mod Intelligence data, and research-queue updates.
- The worker's existing result contract is used directly; no provider categories or freshness values are fabricated. Partial failures are shown separately from a complete sync.
- The preceding commit passed workflow `53228290175` and published `v0.1.102` with Windows installer and portable ZIP. The diagnostics UI change is committed separately and requires its own CI/package verification.
- Safe cleanup remains blocked on a full reference audit and explicit confirmation/backup/rollback design. No automatic deletion is allowed.


### Verified follow-up — restore migration and retention reference safety (2027-01-02)

- The restore API now has an end-to-end regression that restores a schema-v3 backup, recreates the Farm Research table through the current additive initialization path, advances to schema v5 and preserves player-profile and market-observation data.
- The retention preview now counts old market observations referenced by `price_alert_events` and reports them separately from candidates that pass this reference check. Mod Intelligence observations remain explicitly protected.
- A dedicated API regression inserts an old market observation and an alert event that references it, then verifies that it is excluded from the eligible cleanup count.
- Validation: workflow `53317694329` passed **334 Python tests** at **88% coverage**, plus Ruff, frontend checks, dependency audit and Python distribution validation. Windows package job for this exact commit is pending; no new release is claimed.
- The previous published release remains `v0.1.105` with Windows installer and portable ZIP. Interactive migration/restore acceptance on the user's Windows installation remains open.
- No deletion endpoint exists. Any future cleanup still requires explicit confirmation, a safety backup, worker pause, transaction/rollback and a final reference audit.

## Historical price scenario analysis

- [x] Add an empirical scenario endpoint at `/api/market/price-scenarios`.
- [x] Keep each series isolated by item, category, source, league, quote currency and price kind.
- [x] Report median, P10/P25/P75/P90 and observed extremes from adjacent historical changes.
- [x] Exclude stale/thin series and duplicate timestamps.
- [x] Display the historical ranges in the Market Regime view.
- [x] Explicitly label the output as historical evidence, not a forward forecast or fixed-horizon probability.
- [x] Validate the feature in CI and publish the resulting Windows package after all release checks pass; v0.1.108 contains the application implementation.



### Verified increment — Historical scenario API/UI integration (2027-01-02)

- Added API integration coverage using persisted SQLite observations for listing, completed-trade and separate-source histories; verifies league isolation, provenance, sample counts and explicit historical-only limitations.
- Added invalid-query and empty-qualified-history API regressions.
- Added a dashboard contract test verifying the Market Regime scenario table, API refresh wiring and empty-history fallback.
- Workflow [53320975154](https://github.com/OPuder/PoE-2-Market-Terminal/actions/runs/53320975154) passed **342 Python tests at 88% coverage**, Ruff/format, frontend utility tests, JavaScript syntax, dependency audit and Python distribution validation.
- This was a test-only follow-up to the already published application implementation in **v0.1.108**; release detection correctly skipped a redundant Windows version/package. The v0.1.108 Windows native build, installer/portable assembly and package smoke tests had passed in workflow **53320273244**.
- Remaining acceptance: inspect scenario results against the user's live stored league data in the packaged app. Historical intervals remain descriptive, irregularly spaced observations, not fixed-horizon forecasts or executable liquidity.


## Verified increment — portfolio/risk/FX integration and Windows runtime smoke tests (2027-01-02)

- Added a cross-workspace API regression for paper portfolio, active-league FX, market mark-to-market, configurable risk limits and the separation between the real stash profile and paper wallet. It verifies that switching Standard → Hardcore invalidates Standard-only FX and market marks without losing the paper ledger.
- Added a schema-v4 migration fixture. Existing player profile, settings, market history and paper transactions survive the additive migration to schema v5; newly added settings/FX provenance columns receive safe legacy defaults.
- Added `--smoke-test` to the native desktop executable. It starts the real local API without requiring WebView2 or a GUI, checks the health endpoint, shuts the API down, and exits non-zero on startup/shutdown failure without opening a blocking message box.
- The Windows workflow now executes the built native EXE in that mode and verifies its SQLite database is initialized. Packaging workflow changes are included in release detection so changes to the Windows acceptance pipeline receive a fresh packaged build.
- Workflow [53323549166](https://github.com/OPuder/PoE-2-Market-Terminal/actions/runs/53323549166) passed **347 Python tests at 88% coverage**, Ruff/format, frontend utility tests, JavaScript syntax, dependency audit and Python distribution validation.
- Windows native EXE smoke test, portable/installer assembly, previous-version installation, in-place upgrade, uninstall and user-data preservation smoke tests all passed. Release **v0.1.110** is published: https://github.com/OPuder/PoE-2-Market-Terminal/releases/tag/v0.1.110
- Remaining manual acceptance is limited to host-dependent behavior: real Windows notification/audio delivery and click-through while minimized, a real user-data backup/restore walkthrough, and reviewing current live feed/Farm Research data in the packaged app. Cloud CI cannot truthfully certify those host/user-data conditions.


## Verified increment — Evidence-driven Tablet/Waystone research suggestions (2027-01-02)

- Added `GET /api/research-queue/suggestions` and a Mod Intelligence panel that proposes exact Tablet/Waystone combinations with stale observations, insufficient comparable samples or no trusted Divine normalization.
- Candidate evaluation is isolated by league, source, price kind and quote currency. Exact family, base, tier and complete modifier sets remain distinct; estimates, future observations and missing tiers are excluded.
- Existing queue tasks are suppressed from suggestions. The user explicitly adds a candidate to the manual-review queue; no trade-site request, listing scrape or automated trade is performed.
- Suggestions show the reason, sample count, priced sample count, source, price kind, latest observation and age. Priority is an evidence-gap ordering, not a profit score.
- Regression tests cover stale/low-sample/unpriced cases, source isolation, tier/modifier/league/price-kind boundaries, existing-task suppression, future data, missing tiers and API validation.
- Workflow [53325549317](https://github.com/OPuder/PoE-2-Market-Terminal/actions/runs/53325549317) passed **352 tests**; Ruff, formatting, frontend checks, dependency audit and Python distribution validation passed. Windows packaging/release publication is being checked separately.
- Remaining: include exact Tablet/Waystone watchlist targets even when no observation exists, and verify the suggestion panel with real stored data in the packaged Windows app.
