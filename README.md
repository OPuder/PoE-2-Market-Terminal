# PoE 2 Market Terminal

A local-first market intelligence and paper-trading terminal for Path of Exile 2.

> **Product design:** See [docs/PRODUCT-DESIGN-BRIEF.md](docs/PRODUCT-DESIGN-BRIEF.md) for the consolidated product vision, UI/UX direction, League Start Coach concept, portfolio/project workflows, and user-approved design decisions. This is a concept brief, not an implementation-status report.
>
> **Product roadmap:** See [docs/PRODUCT-ROADMAP.md](docs/PRODUCT-ROADMAP.md) for the consolidated feature requirements, current baseline, limitations, open decisions, acceptance criteria, and delivery plan.

## Goals

- Monitor currency, uniques, rares, and crafting materials.
- Normalize market prices into Divine Orbs.
- Track historical observations and distinguish listings from completed trades.
- Detect spreads, arbitrage candidates, unusual price moves, and potentially underpriced listings.
- Provide configurable alerts, portfolio tracking, and paper trading.
- Keep all trading decisions manual. The application does not execute trades.

## Initial paper-trading profile

| Setting | Initial value |
|---|---:|
| Virtual starting capital | 100 Divine |
| Maximum position size | 15 Divine |
| Maximum invested capital | 75 Divine |
| Reserved capital | 25 Divine |
| Maximum loss per position | 3 Divine |
| Maximum simultaneous positions | 8 |

These are configurable simulation defaults, not financial guarantees or recommendations.

## Data quality principles

Every market observation should retain its source, retrieval timestamp, league, item/category, and quote currency. Listings must not be presented as confirmed sales. Where completed-trade data is unavailable, the UI must label values as asking/listing prices or estimates.

## Planned architecture

- Local desktop-friendly web UI
- Python backend and typed market-data adapters
- SQLite persistence
- Import/snapshot pipeline with source-aware normalization
- Analysis engine for spreads, trends, alerts, and portfolio valuation
- Automated tests and CI

## Windows installation and automatic updates

See [Windows desktop release instructions](docs/WINDOWS_UPDATES.md). Each successful push to `main` runs linting and tests, builds a native Windows desktop application, and publishes a versioned GitHub Release with a per-user installer EXE and a portable ZIP. Start either package through `PoE2MarketTerminalLauncher.exe`; it checks for updates before opening the native desktop window. No terminal or manually opened browser is required. The updater verifies the downloaded package checksum and keeps the SQLite database in the Windows user's Local AppData directory, outside replaceable application files.

## Status

The Windows launcher and release packaging have been implemented and previously published. Each new main-branch change must still pass its own quality gate and Windows packaging job before it is treated as release-verified. Data-source coverage, rate limits, and the availability of reliable sold-price data must be verified before treating any metric as realized market value.

## User interface

The dashboard is displayed inside the native Windows desktop window (the local service listens on `http://127.0.0.1:8765`). It uses a compact multi-view layout (Overview, Market Explorer, Watchlist, Paper Portfolio, Alerts, Data Sources and Settings) rather than one long scrolling page. The interface is currently English-first and includes original item-category artwork. Market Explorer observations support hover, click/tap and keyboard-focus inspection, plus a side-by-side comparison tray for up to four observations. Market prices are only shown when they exist in the local observation store; the category artwork is illustrative and does not represent live item listings. Configurable portfolio risk and the local Tablet/Waystone research queue are implemented. Price-alert rules and event history are persisted; in-app notifications and sound are available while the application is running, but packaged Windows notification behavior and minimized-state delivery still require acceptance testing.

## Settings and game profile

Settings are persisted locally in SQLite through `GET /api/settings` and `PUT /api/settings`. The current challenge league is selected automatically on first launch; Standard and the league IDs returned by poe.ninja are available in the selector. Softcore and Hardcore are saved as the active game profile. Because the supported poe.ninja aggregate feed is not mode-specific, the UI does not claim that those feed prices belong exclusively to one mode.

The global price-check hotkey defaults to Ctrl+Shift+D and supports validated modifier/key combinations. Windows registration status is shown in Settings; a newly saved shortcut is activated after restarting the app. Notification and sound toggles are persisted independently. Price alerts create local events and can trigger in-app/browser notifications and a short local tone while the application is running. Browser notification permission is required, and delivery while minimized or fully closed is not guaranteed until packaged Windows acceptance testing is complete.

## Mod-combination intelligence and stash regex

The **Mod Intelligence** workspace stores observed prices for complete item-base + modifier combinations, grouped by league. It reports sample count, Divine-normalized median and range, and — only where base-only observations exist — the observed price difference versus that base. A complete item price is never misrepresented as the standalone value of one affix.

The regex builder creates Path of Exile 2 stash/vendor search groups for the selected base and every selected modifier, with AND matching and a 250-character length check. Paste a fitting result into the in-game search field. Use the English client wording for the most reliable matches. Tablet and Waystone combinations are grouped by exact family, base, tier and modifiers. The Mod Lab sorts by observed premium over a comparable base-only item, not raw listing price; this is not a guaranteed profit estimate.

Exact Tablet/Waystone combinations can be added to a local research queue, deduplicated by family/base/tier/league/mod set, prioritized and moved through review states. The app can copy search details and open the official league search page, but the user must enter filters and review offers manually. No background trade-site queries are sent.

The Crafting EV panel calculates batch cost, expected net profit, ROI, loss probability, target-profit probability, expected valuable hits and break-even hit chance. Users enter their own probability distribution and expected realizable sale prices; the distribution must total 100%. The inventory fill helper uses manually entered free slots and item dimensions. Strategies can be saved, loaded and compared (2–4 at a time). No official modifier odds are invented, and no crafting/trading actions are automated. Verified game-mechanics odds, sensitivity analysis and fully sourced market-price integration remain future work.

## Live PoE 2 market ingestion

The app can sync all 15 currently documented public poe.ninja PoE 2 exchange overview categories (including Currency, Fragments and Breach/Catalysts), plus supported unique equipment and tablet feeds. The current active challenge league is selected automatically by default; Standard and other leagues returned by poe.ninja can be selected in Settings. The selected league is applied to supported background refreshes and Price Checker searches. Current-league lookup is cached for one hour. An explicit `POE2_LEAGUE` environment setting remains an override. A backend background worker starts with the local app and refreshes the supported feeds on the configured cadence (one hour by default and as the enforced minimum). It stores timestamped listing snapshots and exact item-base/modifier combinations in SQLite, exposes its state in Data Sources, and uses conditional ETag/Last-Modified requests. HTTP 429 responses honour Retry-After (with a conservative minimum cooldown); transient failures use exponential backoff up to six hours. The browser no longer runs a second competing hourly sync loop. poe.ninja's API has no stability guarantee.

The documented public poe.ninja economy API does **not** expose rare-item affix market listings. Rare-item support therefore includes a Ctrl+C item-text importer that pre-fills the base and candidate modifiers for review; the user records a visible asking price. The app does not scrape undocumented trade endpoints, claim those prices are completed sales, or infer standalone affix prices from whole-item listings.

## Ingame-style price check

The Windows application starts an optional global hotkey companion. Hover an item in PoE 2 and press **Ctrl+C**, then the configurable global price-check shortcut (default **Ctrl+Shift+D**) to open the local Ingame Price Check workspace with the copied item text. The shortcut is configured in Settings; changing it requires an application restart, and Windows registration conflicts are reported. The parser extracts the item name, base and candidate modifiers for review and opens the official PoE 2 trade search page for the selected league. After checking the visible offers, enter a verified asking price to save a timestamped `listing` observation to SQLite.

This first integration is a clipboard-driven price-check workflow, not an embedded trade-site scraper: it does not yet fetch or rank live trade listings automatically. Trade-site offers remain subject to user review, and saved asking prices are not represented as completed sales. The companion uses a Windows global hotkey and is only started by the packaged Windows entry point. The Exiled Exchange 2 project is MIT-licensed; this implementation is an independent integration and does not copy its Electron overlay or parser source.

### Category artwork

The Market categories use Path of Exile 2 item artwork served by PoE2DB: Divine Orb, Temporalis, Silk Robe base art (gold-framed to represent rare gear), and Essence of the Abyss. Existing local SVGs remain as fallbacks if the remote artwork is unavailable. Artwork source pages: https://poe2db.tw/us/Divine_Orb, https://poe2db.tw/us/Temporalis, https://poe2db.tw/Silk_Robe, and https://poe2db.wiki/db/currency/essence-of-the-abyss. Please review the respective source terms before redistributing artwork outside personal/non-commercial use.

## Background market worker and rate-limit policy

The worker only requests the documented public poe.ninja economy endpoints: all 15 documented PoE 2 exchange categories, supported unique equipment and supported tablet feeds. It does not send automated requests to the official PoE trade website, attempt to disguise traffic, or rotate requests to evade limits. Waystones and rare-item/mod-combination checks remain user-initiated: the app can parse copied item text and prepare the official search workflow, while the user reviews offers and saves verified observations. The worker status endpoint is `/api/worker/status`; it reports the configured interval, next run, last successful sync, failures and current cooldown.

## Hideout Warrior intelligence

The Overview includes two research panels:

- **Currency Pulse** compares fresh currency and exchangeable-item listing snapshots with a rolling historical median and recent momentum. It surfaces cautious BUY WATCH / SELL WATCH / WAIT signals with source, age, sample count and confidence.
- **Exchange Matrix** calculates indicative cross-rates across the documented exchange categories, including direct rates to/from the primary reference currency. It retains reported traded volume and most-traded-pair metadata, and expresses rates as units of target per one source item.

The background worker now ingests all 15 exchange overview categories documented by poe.ninja for PoE 2, including Currency, Fragments and Breach/Catalysts. It uses the existing conservative hourly worker, sequential requests, conditional HTTP caching and Retry-After handling. The official schema exposes primary-reference values, reported traded volume, most-traded-pair rates and recent sparkline data; the terminal persists these fields for analysis.

These are market-research signals, not executable trades. Aggregate listing snapshots do not provide a complete bid/ask order book, guaranteed fills, fees, liquidity depth or sale proceeds. The exchange matrix does not claim triangular arbitrage. It adds no additional background requests and reads the existing local SQLite history.

The current implementation sequence and acceptance criteria are tracked in [docs/PRODUCT-ROADMAP.md](docs/PRODUCT-ROADMAP.md). The user-approved product vision and design decisions are recorded separately in [docs/PRODUCT-DESIGN-BRIEF.md](docs/PRODUCT-DESIGN-BRIEF.md).
