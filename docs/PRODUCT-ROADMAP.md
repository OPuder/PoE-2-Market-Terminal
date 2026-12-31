# Product Roadmap & Requirements — PoE 2 Market Terminal

Last updated: 2026-12-31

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

## 2. Current implemented baseline

Based on the repository README and implementation history:

### Market data and storage
- Local Python backend, web UI, and SQLite persistence.
- Supported documented poe.ninja PoE 2 economy feeds for currency exchange, supported unique equipment, and supported tablet feeds.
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

The active league/mode must be applied consistently to Price Checker, Market Explorer, scanner, watchlists, alerts, Mod Intelligence, portfolio valuation, trade-search links, and source jobs where supported.

Acceptance criteria:
- Settings persist across restart.
- Changing league/mode updates all relevant screens and queries.
- Historical observations retain their original league/mode; settings changes never rewrite history.
- Relevant screens show the active profile, e.g. Standard · Softcore.
- Hotkey conflicts are reported clearly and never silently disable the companion.

Open decisions:
- Should current league auto-follow the active challenge league, or can the user pin a named league?
- Should Standard and current league be compared side by side?
- Is Hardcore a separate data partition wherever source data supports it, or a trade-search filter only?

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

### 3.3 Configurable Paper Portfolio and risk profiles

Move current hard-coded limits into persisted portfolio settings.

Required controls:
- Reserved capital as Divine amount and/or wallet percentage.
- Maximum total invested capital.
- Maximum position size.
- Maximum simultaneous open positions.
- Per-position loss warning and optional portfolio drawdown warning.
- Default trade currency and display currency.
- Presets: Conservative, Balanced, Aggressive, Custom.
- Custom mode exposes each limit.
- Preview how changed limits affect current wallet and open positions.

Suggested initial presets are proposals only and require user approval:
- Conservative: 40% reserve, 5% max position, 40% max invested, 4 positions.
- Balanced: preserve current defaults as a starting point: 25 Divine reserve, 15 Divine max position, 75 Divine max invested, 8 positions, 3 Divine loss warning.
- Aggressive: 10% reserve, 20% max position, 90% max invested, 12 positions.

Safety:
- Changing limits never changes balances or transaction history.
- Warn if new limits are below current exposure; never silently liquidate positions.
- Block new trades that violate active limits and explain the exact limit.
- Loss limits are warnings only; never auto-sell.
- Unknown/stale market or FX data must remain unknown, not zero.

Open decisions:
- Reserve as Divine amount, percentage, or both?
- Should aggressive mode permit more concentration or only lower reserve?
- Per-position loss warning, portfolio-wide loss warning, or both?
- Global settings or separate risk profile per league/mode?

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

Open decisions:
- Which tablet types first?
- Minimum sample count for “best” rankings?
- Does “best” mean highest raw price, premium over base, expected profit, or value relative to acquisition cost?
- Prioritize user watchlists or discover combinations from supported feed data?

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
- Notification opens matching item/price-check context.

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
1. Persisted settings schema and migrations.
2. League + Softcore/Hardcore profile.
3. Configurable hotkey and conflict handling.
4. Notification preferences and general settings.
5. Apply active profile consistently across screens and APIs.

### Milestone 2 — Price Checker preview
1. Reusable item preview component.
2. Hover, keyboard focus, touch/click behavior.
3. Complete parsed stats and price provenance.
4. 2–4 item comparison tray.
5. Trade-search action respecting active settings.

### Milestone 3 — Portfolio risk settings
1. Persist risk profiles and custom values.
2. Conservative/Balanced/Aggressive presets.
3. Enforce limits server-side.
4. Exposure preview and existing-position warnings.
5. Test reserve/FX edge cases; ledger must remain unchanged.

### Milestone 4 — Tablet/Waystone intelligence
1. Complete parser and family/tier/mod normalization.
2. Finish Mod Lab UI for family and tier.
3. Exact-combination rankings and comparable baseline.
4. Internal research queue and user review flow.
5. Expand only when supported source data exists.

### Milestone 5 — Price alerts
1. Persist alert definitions/state.
2. Match fresh eligible observations.
3. Dedupe/re-arm/expiry logic.
4. In-app and Windows notifications + sound.
5. Alert history and end-to-end tests.

### Milestone 6 — Trading intelligence and polish
1. Scanner confidence, liquidity and net margin.
2. Charts, watchlists, exports and diagnostics.
3. Compact dashboard and accessibility.
4. Full Windows acceptance and release checklist.

## 6. Information still needed from the user

Sensible defaults can be used, but confirm these before finalizing the corresponding UX:

1. League default: Standard or current challenge league? Can user pin any historical league?
2. Mode default: Softcore, with Hardcore selectable?
3. Hotkey: keep Ctrl+Shift+D as default and allow customization?
4. Reserve: Divine amount, wallet percentage, or both?
5. Risk presets: are Conservative / Balanced / Aggressive right? Keep current 25 Divine reserve / 15 Divine position / 75 Divine invested / 8 positions as Balanced baseline?
6. Alerts: Windows notifications and sound enabled by default? Automatically re-arm after price rises above target?
7. Item comparison: is a 2–4 item comparison tray sufficient?
8. Tablet/Waystone ranking: highest market value, premium over comparable base, or best expected profit?
9. Data policy: confirm unsupported trade-site searches remain user-triggered, with no background scraping.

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

## 8. Immediate next actions

1. Verify latest GitHub Actions run and current main.
2. Build persisted settings foundation (league, mode, hotkey, general preferences).
3. Implement rich Price Checker preview and side-by-side comparison.
4. Add configurable portfolio risk profiles.
5. Complete Tablet/Waystone exact-combination intelligence and queue.
6. Implement durable price alerts with Windows notifications and sound.

---
This roadmap is the working source of truth. Update status as code and tests are completed; never mark planned features complete without verified implementation.
