# Product Design Brief — PoE 2 Market Terminal

**Status:** Concept decisions consolidated; implementation not authorized by this document  
**Decision baseline:** 2027-01-01  
**Repository:** OPuder/PoE-2-Market-Terminal  
**Companion roadmap:** [PRODUCT-ROADMAP.md](PRODUCT-ROADMAP.md)

> This document records the intended product, UX, visual direction and user-approved decisions from the concept discussion. It is a design brief, not proof that features are implemented. The existing codebase, current limitations, acceptance criteria and delivery status remain tracked in the product roadmap. Do not mark planned features complete merely because they are described here.

## 1. Product vision

Build a local-first, PoE2-inspired desktop market terminal for players who want to understand and manage the in-game economy: monitor markets, compare prices, identify potential opportunities, evaluate item/mod combinations, plan crafting and trading strategies, and track their own economic progress.

The product should feel like a professional trading terminal shaped by the atmosphere and visual language of Path of Exile 2—not a generic fintech dashboard and not a cluttered game overlay.

The product must remain useful to casual players and powerful enough for dedicated traders, crafters, farmers and investors. Complexity should be progressive and configurable.

### Core principles

1. **Evidence before recommendations.** Every signal should show its basis, source, timestamp, league, price type, sample size, freshness and uncertainty where available.
2. **No fabricated certainty.** Separate asking listings, completed trades and estimates. Never invent unavailable prices, sale proceeds, drop rates, modifier odds or market depth.
3. **Player remains in control.** No automatic purchases, sales, trades, crafting actions or portfolio bookings. Prepare and explain; the player decides and performs.
4. **Local-first and privacy-conscious.** Personal portfolios, journals, projects, settings and coach knowledge are local by default. Optional sync is not a prerequisite.
5. **No mandatory AI.** The product and all core features must work without local LLMs, cloud AI, API keys, VRAM or AI subscriptions.
6. **Resource-aware.** The terminal should avoid interfering with PoE2 gameplay and offer configurable background activity and a low-resource Gaming Mode.
7. **Honest integration.** Prefer documented/official sources, respect terms and rate limits, and do not scrape undocumented trade endpoints or evade restrictions.
8. **Configurable without being overwhelming.** Provide sensible defaults, beginner/pro presentation, optional guidance and user-controlled layouts.
9. **Historical context stays historical.** League and game-version data must never silently contaminate current-market values.
10. **Accessibility is foundational.** Color is never the sole carrier of meaning; keyboard, scaling, contrast and reduced-motion support are part of the design.

## 2. Target experience and user profiles

Provide configurable profiles that can be combined, copied, renamed and switched at any time:

- **Casual Trader:** approachable summaries, straightforward price checks and fewer notifications.
- **Hardcore Trader:** detailed market movement, arbitrage research, filters and statistics.
- **Crafter:** Mod Intelligence, base/mod combinations, crafting cost and risk analysis.
- **Farmer:** farming research, material prices, demand evidence and time-return tracking.
- **Investor:** capital allocation, market trends, portfolio risk and longer-term opportunities.

Profiles prioritize and arrange the experience; they must not hide underlying data or change the truth of a market observation. User-created profiles remain possible.

The existing Guided / Pro preference is retained as a separate presentation choice:
- **Guided:** short explanations, next steps, info icons and optional tours.
- **Pro:** compact tables, denser information and fewer beginner explanations.
- Users can switch at any time. Help remains available in either mode.

## 3. Information architecture and navigation

### Main navigation

Use a fixed left navigation rail with clear names and PoE-inspired icons. Default state is expanded (icon + text); users can collapse it to icon-only. Main workspaces include, as applicable:

- Dashboard / Overview
- Market
- Arbitrage / Exchange
- Scanner
- Forecasts / Market Regime
- Portfolio / Economic Dashboard
- History / Trading Journal
- Mod Intelligence / Crafting
- League Start Coach
- Projects / Strategy Manager
- Settings
- Help / Knowledge Base

The final grouping and naming should be validated during the visual design phase. Do not create duplicate destinations for the same underlying workflow.

### Context-aware navigation

Keep primary areas visible. Show relevant subareas based on the active workspace/profile, but never make a feature inaccessible solely because a profile does not emphasize it. Add:
- Universal search / Command Palette across functions, items, currencies, mods, strategies, projects, trades and settings.
- Search history, favorites, filters and direct actions.
- Pinned workspaces, recent tools and customizable shortcuts.
- User-adjustable navigation and dashboard modules.

### Windows and workspaces

Plan a flexible multi-window desktop experience. Market, Scanner, Charts, Portfolio and Coach may be opened in separate movable windows, arranged across monitors and restored per user profile. This is optional; the default single-window experience must remain coherent. Layouts should adapt to large monitors, laptops and smaller windows without clipping important information.

## 4. Visual identity and design system

### Overall direction

**Hybrid professional trading terminal + distinctly PoE2-inspired fantasy atmosphere.**

- Dark stone, weathered metal and restrained gold ornamentation.
- Mystical accents and runic details, used sparingly.
- Strong contrast and calm surfaces for dense data, tables and charts.
- Atmospheric textures are appropriate for dashboard and section backgrounds; data-heavy areas should remain clean and readable.
- The result must clearly evoke PoE2 without copying the official Path of Exile logo or reproducing a specific in-game item as the product identity.

### Logo concept

Create a unique mystical-artifact emblem: dark weathered metal, gold details, mystical runes and a glowing core. The core color direction combines deep violet and dark red; exact balance is to be decided using visual previews. The silhouette must remain recognizable at Windows icon size.

Create a consistent logo family:
- Full emblem + “PoE 2 Market Terminal” wordmark.
- Standalone Windows/application icon.
- Compact emblem for navigation and loading states.

### Typography and components

- Classic PoE-inspired fantasy lettering for headings and area names.
- Highly legible body text, descriptions, prices, small numbers and tables.
- PoE-like buttons, item slots, rarity frames, gold borders and restrained magical effects.
- Normal buttons: dark metal with gold edge.
- Important actions: stronger gold emphasis and subtle glow.
- Dangerous actions: dark red/red edge.
- Disabled actions: muted metal.
- Visual effects must never obscure information or imply a trading signal.

### Semantic colors

Colors convey information, not decoration. Keep two independent color systems:
1. **PoE item identity:** rarity/category colors and item frames.
2. **Trading semantics:** e.g. green positive/up, red negative/down, gold opportunity/attention, neutral calm states.

Never make a green item frame mean “profitable”. Every signal must also have text/icon/shape cues so color is not the only indicator. Include colorblind-safe modes.

### Motion and loading

Subtle transitions and atmospheric effects are allowed. Motion defaults on but can be reduced or fully disabled. Glow can be reduced separately. No function or information may depend on animation.

First launch may show an atmospheric intro; later launches should go directly to the dashboard by default. The intro can be re-enabled. Loading design: artifact emblem, dark stone, violet/red glow, slim gold progress indicator and clear status text; respect motion settings.

## 5. Dashboard, market and data presentation

### Dashboard

Customizable modules/tiles:
- Move, hide, resize and rearrange.
- Sensible default for Guided users.
- Save layouts per profile/workspace.
- Restore defaults.
- Keep critical status and actionable information easy to find.

Use a summary-first hierarchy: key KPIs and important signals at the top, charts beneath, detailed tables/raw data lower down. The user can customize this layout.

### Market workspaces

Offer both:
- Visual card view as a beginner-friendly default.
- Compact table/list view for Pro users.

Users can switch view style independently at any time; remember their choice. Tables need search, quick filters, expandable advanced filters, clear sorting, useful sticky headers and item detail previews. Every item/category should have an image or consistent replacement icon; no broken blank placeholders.

Use real item art where available and legally usable. Otherwise use consistent original category artwork/icons. Rarity/category frames should be clear and consistent.

### Item details

Combine:
- PoE-like item tooltip / item identity at the top.
- Professional market analysis beneath: observed prices, price history, offers where supported, sample quality, provenance and Mod Intelligence.
- Explanation depth adapts to Guided/Pro mode.

Do not claim unavailable item properties or completed-sale prices. Exact base, family, tier and complete modifier combinations must remain distinct.

### Charts and tables

- Professional dark charts with restrained gold lines and clear axes.
- Green/red for trading movement, not decorative gradients.
- Standard readable charts first; optional advanced indicators/tools for experts.
- Tables remain compact but readable, with category icons and explicit units.
- Use explicit source, timestamp, freshness, price kind and sample count where available.

### Status and feedback

Show subtle loading/status indicators plus last-update time and connection quality. Provide a central process/diagnostics view for active, paused or failed tasks, source status, refresh times and resource use.

Errors should lead with a friendly explanation and suggested fix; technical detail is expandable and copyable. Distinguish loading, success, partial success, stale, offline, warning and failure states.

## 6. League Start Coach — deterministic, non-AI system

### Product boundary: no AI dependency

The user decided to remove AI functionality from the current product scope to avoid complexity, external dependencies, cloud costs, API-key management and local GPU/VRAM requirements.

Do not implement:
- Local LLM integration or model management.
- Cloud AI/API-key integration or subscriptions.
- AI Control Center, token/cost tracking or model switching.
- Any feature that requires an LLM.

The Coach remains a fully useful, rule-based and data-driven advisor. It may use deterministic calculations, explicit rules, statistics, stored knowledge and structured decision trees. Do not describe it as generative AI or imply it can freely understand arbitrary natural-language prompts.

### Coach interaction

Use a chat-like workspace combined with:
- Suggested questions / quick prompts.
- Structured answers from market data and rules.
- Strategy cards.
- Clear calculations, assumptions, sources and next steps.
- Direct links into Market, Scanner, Arbitrage, Mod Intelligence, Portfolio, History and Projects.

Example quick questions:
- “What can I do with 20 Chaos?”
- “What is worth researching right now?”
- “What can I craft with my current budget?”
- “What are the risks in this plan?”

Where a question cannot be answered from supported data/rules, say so and explain what is missing. Do not fake a conversational AI capability.

### Coach learning path

- Guided path from zero currency to advanced economic play, but users may freely explore, skip steps or disable the plan.
- Start at zero currency by default; users can enter or update actual starting capital at any time.
- Combine predefined learning strategies with strategies derived from current supported market data.
- Teach crafting fundamentals and examples, then provide live-data cost/profit/risk analysis where evidence permits.
- Chapters and practical tasks may track learning progress; avoid separate quiz/challenge gameplay or forced gamification.
- Track learning competence separately from wealth/virtual-currency progress.
- Daily/weekly goals are optional and adapt to playtime, capital, progress and market conditions; no forced grind.
- Specializations (Trader, Crafter, Farmer, Investor, etc.) are combinable and switchable.
- Difficulty is user-selectable and can be adjusted based on demonstrated understanding, with manual override.
- Expert users get direct access to all features; optional knowledge assessment may estimate experience but must not gate functionality.
- Personal league plan and progression are optional and can be disabled or changed at any time.
- Reports are optional, manually accessible and configurable.

### Coach intelligence and personalization

The Coach may use:
- Current market evidence and data quality.
- Personal results and recorded decisions.
- Strategy and crafting history.
- Market phase and patch/league context where evidence exists.
- User-defined risk profile, capital and available playtime.
- Optional anonymized community benchmarks only when sample size and privacy are sufficient.

Persist a local, user-visible knowledge profile across leagues: preferences, demonstrated knowledge, successful/failed strategies, strengths, recurring errors and historical experience. Users can inspect, edit, export, delete or disable this profile. Historical prices and strategies must be labelled historical and never carried forward as current facts.

The Coach should transparently report confidence, sample size and data quality. It must be allowed to say “no reliable recommendation” when evidence is insufficient. Track forecast accuracy, price error and missed predictions; retain errors and explain why forecasts missed.

### Coach roles and presentation

Provide configurable role modes such as Mentor, Analyst, Economic Advisor and Risk Guardian. Users may switch roles or allow context-based suggestions, but can always override. Personality presets: Professional, Veteran and Hybrid; technical quality remains consistent while explanation depth/style changes. Language and verbosity/directness/technicality are configurable.

Coach area has dedicated PoE-styled identity, role/status indicators, strategy cards, structured conversation, history and its own customizable dashboard. Coach name and appearance can be changed; neutral/no-avatar presentation is allowed.

Activity settings: Passive (on request), Normal (important hints), Active (intensive monitoring) and Expert (detailed analysis/early warning). Frequency, quiet hours and notification channels are independently configurable.

## 7. Strategy projects and capital management

### Strategy project system

Support multiple simultaneous strategy projects. Each project contains:
- Budget and allocated/bound capital.
- Material and shopping lists.
- Cost, fee and potential net-return calculations.
- Steps, progress and dependencies.
- Time plan, risk and assumptions.
- Forecast versus actual outcome.
- Notes, history and links to items/trades.
- Pause, resume, copy, edit and archive actions.

Projects can be created manually or from a Coach proposal. The player reviews and confirms any proposed project before starting it.

### Dynamic project steps

Each step should explain:
- What to do.
- Required materials.
- Estimated/current cost.
- Expected result.
- Risks and assumptions.
- Relevant market data and last update.

Users can skip, edit or reset steps. Re-evaluate future steps when market conditions change; do not silently rewrite completed actions.

If a project becomes unattractive, provide a full reassessment:
- Original versus current forecast.
- Already invested and still-bound capital.
- Estimated loss if stopped now.
- Possible recovery/resale routes for materials/items.
- Alternative paths and their risks.
- Clear recommendation to continue, adjust, pause or stop.

Avoid sunk-cost reasoning: already spent currency is not a reason to commit more.

### Capital Manager and Economic Dashboard

A central Capital Manager evaluates projects together, considering:
- Free and bound capital.
- Reserve and liquidity.
- Expected return and risk.
- Duration/capital lock-up.
- Project dependencies and overlap.
- Portfolio concentration and competing opportunities.

It may recommend prioritization or reallocation, but never moves funds or books trades automatically.

The Economic Dashboard includes total assets, free capital, bound investment, realized profit/loss, unrealized/open forecast, active/paused projects, risk, portfolio development and drill-down to individual trades/projects.

Keep realized outcomes separate from open forecasts.

## 8. Portfolio, items and Trading Journal

### Portfolio valuation

Combine automatic market-based valuation where supported with manual values/corrections. Show distinct valuation types:
1. Current asking/listing prices.
2. Completed-trade evidence.
3. Estimated market value.

Show freshness, sample size, source and uncertainty. Do not double-count an item and capital already committed to it. Where possible, distinguish indicative paper value from realistically realizable value.

### Item portfolio

Each item record may include:
- PoE-style item identity/art and category.
- Current estimated value and valuation type.
- Full mods and exact base/family/tier.
- Acquisition cost and date.
- Source/provenance.
- Current status (held, listed, sold, consumed, assigned to project).
- Profit/loss and price history.
- Project association.

Organize with categories (Currency, Uniques, Rares, Crafting Bases, Materials, etc.) plus custom collections, filters, search and project assignment. Highlight potentially valuable items and supported sell opportunities without promising a sale.

Import paths should combine manual entry, supported file/source imports, captured trades and project outputs. Deduplicate records and allow user correction. Account integration is optional and must never be assumed available.

### Trading Journal

Record each trade with buy/sell price, fees, realized P&L, time invested, capital lock-up, item/mod data, date, notes/screenshots and linked project/strategy. Support automatic capture only where a reliable permitted source exists, plus manual entry and imports. Mark uncertain entries for review; never invent missing trade details.

Performance analytics:
- Win rate and average profit/loss.
- Return on invested capital.
- Profit per hour where time data is available.
- Performance by strategy, item category and market phase.
- League-long development.
- Forecast versus actual outcomes.

Do not infer strong trends from tiny samples.

## 9. League and game-version management

Maintain a separate economic context for every league and supported game version:
- Portfolio, projects, journal, Coach progress and statistics.
- Market history and source observations.
- League-specific settings and watchlists.
- Archived completed leagues.
- Cross-league comparisons with historical labels.

Detect new leagues automatically only when reliable information is available. Prompt/prepare the transition, archive the previous league and let the player choose which preferences, watchlists and strategies to carry forward. Do not carry old prices, valuations, meta assumptions or portfolio values into a new league as current data.

Track game-version/patch changes affecting items, modifiers, skills and crafting mechanics. Preserve the historical association of records with their original version.

## 10. Alerts, favorites and risk

- Configurable event types and channels: in-app, sound and desktop notification where supported.
- Sound preview, volume, mute and quiet hours.
- Avoid duplicate/noisy alerts.
- Favorites for currency, items and trading opportunities, plus user-created lists.
- Market anomaly warnings explain deviation from a baseline and plausible causes only when supported; mark suspicious data as suspicious, not certainly wrong.
- Opportunity evaluation includes expected benefit, fees, risk, evidence quality and assumptions.
- Forecasts are not guarantees.
- Users set a personal risk profile based on capital, experience, playtime and loss tolerance; it is editable at any time.
- Show warnings and alternatives for poor/overpriced investments; player decides.

## 11. Data sources, privacy and offline behavior

### Source management

Use a flexible source registry:
- Prefer official/documented sources.
- Public sources only where terms permit.
- Respect rate limits, caching and backoff.
- Allow user prioritization/deactivation where appropriate.
- Automatically fail over only to compatible, trustworthy sources.
- Show source, timestamp, freshness, conflicts and data quality.
- Mark unavailable or contradictory values clearly.

No automated trades, undocumented endpoint scraping, hidden request rotation, botting or rate-limit evasion.

### Privacy and storage

- Local-first storage for personal data and history.
- Encrypted storage for sensitive credentials only if a future non-AI integration genuinely requires them; no API-key management is in current scope.
- Optional sync is not required.
- Granular permissions for any future connected data source.
- User can inspect, export, delete or disable personal knowledge/history.
- Local database with backups, restore points, integrity checks, export/import and efficient historical archiving.

### Offline

As much of the app as possible should remain useful offline: local portfolio, projects, rules, plans, simulations, journal, saved knowledge and history. Live/community market data is unavailable offline and must be clearly marked. Never describe offline analysis as live or current.

## 12. Performance, updates and quality

### Resource management

Provide CPU, RAM, disk and network diagnostics, configurable refresh intervals, background priorities and resource limits. Gaming Mode should reduce background work and keep the terminal from competing unnecessarily with PoE2. No local AI model or GPU/VRAM usage is required.

### Updates and release channels

- Optional automatic updates.
- Clear release notes and visible changes.
- Backup before update and rollback/recovery path.
- Preserve profiles, settings and historical data.
- Stable, Beta and Experimental channels; users can return to Stable.
- Larger feature changes may be opt-in.

### Quality expectations

- Keep automated tests for calculations, data provenance, storage, imports, migrations and cross-workspace interactions.
- UI changes require executable frontend behavior tests plus documented keyboard/responsive acceptance.
- Packaged Windows app needs install/update/rollback/data-preservation smoke tests.
- Do not call a feature release-verified until its required checks pass.
- Record manual acceptance gaps explicitly.

## 13. Accessibility and customization

Provide a complete accessibility system:
- Scalable font sizes and UI scaling.
- Contrast modes.
- Colorblind-safe palettes and redundant non-color indicators.
- Full keyboard navigation and visible focus.
- Screen-reader support for core workflows.
- Reduced-motion and animation-off modes.
- Adjustable density and panel visibility.
- Mouse, keyboard and touch interaction where applicable.

Provide theme presets (e.g. Classic, Minimal, Custom) and custom display settings. Semantic trading colors must remain consistent across themes.

## 14. Localization

Launch with German and English. Design all UI strings, help, settings, alerts and documentation for further localization. Allow English-original PoE terminology to remain visible optionally. The current codebase is English-first; the bilingual requirement is a target, not a claim about current implementation.

## 15. Onboarding and help

- Short, skippable first-run setup for interface mode, display, basic preferences and dashboard orientation.
- Guided tour offered on first start, never forced; restartable from Help.
- Central searchable knowledge/help area with categories, instructions, FAQs and glossary.
- Contextual help in each workspace.
- Short inline explanations plus optional info-icon detail.
- Trading terminology gets concise inline explanation and a searchable glossary.
- Error messages lead with plain-language explanation and recovery suggestion; technical details can be expanded/copied.

## 16. Delivery principles and proposed order

The following is a planning sequence, not a promise that each milestone is already implemented. Reconcile every step with the live [PRODUCT-ROADMAP.md](PRODUCT-ROADMAP.md) before implementation.

1. **Baseline and reliability:** audit existing behavior, data provenance, market-source limitations, persistence, release and Windows acceptance gaps.
2. **Core UX foundation:** navigation, design tokens, typography, semantic colors, responsive shell, Guided/Pro consistency, accessibility foundations.
3. **Market and item experience:** Market Explorer, item details, scanner/candidate review, alerts, watchlists and source diagnostics.
4. **Mod Intelligence and crafting:** exact base/family/tier/mod comparisons, evidence quality, crafting cost/risk and research workflows.
5. **Portfolio and Trading Journal:** item records, manual/import flows, valuation provenance, trade ledger and performance analytics.
6. **Projects and Capital Manager:** multi-project planning, dynamic steps, bound/free capital and Economic Dashboard.
7. **Rule-based League Start Coach:** structured Q&A, strategy cards, guided path, personal knowledge and cross-workspace handoffs—without LLMs.
8. **League/version management:** archives, patch-aware history, safe transition and cross-league analysis.
9. **Advanced desktop workflows:** multi-window layouts, command palette, custom shortcuts and deeper profile customization.
10. **Polish and release:** localization, themes, performance modes, accessibility validation, stable/beta/experimental process and full packaged acceptance.

### Explicit implementation boundary

This design brief authorizes documentation of the agreed concept only. It does not authorize implementation, refactoring, dependency changes, new AI integrations or broad UI changes. Before code work begins, review this brief against the current roadmap and obtain explicit approval for the next implementation scope.

## 17. Open design work for visual preview (not blockers to this brief)

The following details are intentionally left for the visual design phase rather than guessed:
- Exact logo silhouette and violet/red balance.
- Final font pairing and type scale.
- Exact palette values and contrast variants.
- Final navigation labels/grouping.
- Dashboard default module arrangement.
- Detailed card, table, tooltip, chart and dialog components.
- Window docking behavior and compact breakpoints.
- Icon artwork and legal/source review for any third-party game art.

Create visual previews after reviewing this brief. The user should choose/approve the visual direction before rebuilding the application UI.


## 18. Visual concept approval — first dashboard direction (2027-01-01)

The user reviewed the first generated visual dashboard concept and explicitly said that the direction looks very good. Treat this as the preferred visual baseline for the next design previews.

### Approved visual direction

- Keep the hybrid dark-fantasy + professional trading-terminal style.
- Dark stone / weathered metal surfaces, ornate but restrained gold frames and accents.
- Deep violet and subtle dark-red magical highlights.
- PoE2-inspired iconography and original fantasy artwork; do not copy the official Path of Exile logo or claim generated artwork is official game art.
- Strongly readable data panels: clean dark surfaces, high-contrast typography, clear prices, labels, axes and units.
- Use atmospheric artwork mainly in the shell, headers, navigation and feature cards. Keep dense tables, charts and numerical analysis calm and uncluttered.
- Maintain the existing information architecture: fixed left navigation, central market/chart workspace, supporting panels for top items, alerts and portfolio, and quick access to Market, Mod Intelligence, League Start Coach, Portfolio and Trading Journal.
- The interface should feel like one coherent desktop application, not a collection of unrelated fantasy screens.

### Dashboard composition to use as a starting point

1. **Application shell:** recognizable emblem/wordmark, league and game-version context, connection/update status and settings.
2. **Navigation:** Dashboard, Market, Mod Intelligence, League Start Coach, Portfolio, Trading Journal, Strategy Projects, Scanner, Settings and Help.
3. **Top summary:** configurable market/currency indicators and portfolio summary. Values must come from real supported data in the implemented app; mockup values are illustrative only.
4. **Primary workspace:** prominent market overview chart with selectable time ranges and explicit units/source/freshness.
5. **Supporting analysis:** Top Items, current alerts, market statistics and portfolio overview.
6. **Feature shortcuts:** Market, Mod Intelligence, League Start Coach, Portfolio and Trading Journal.
7. **Status/footer:** app/build information, update status and release notes where useful.

### Important data-integrity rule for visual mockups

Generated mockups may contain placeholder prices, league names, version numbers, volume figures, performance percentages, sample items or fabricated status messages. These are visual placeholders only and must never be copied into product requirements as factual market data or represented as live/verified data. Actual UI must display only values returned by supported data sources or clearly marked user-entered/demo data, with provenance and freshness where applicable.

### Next visual-design sequence

Create separate, consistent previews for:
1. Logo and application identity.
2. Dashboard refinement.
3. Market workspace (search, filters, cards/table and item details).
4. Mod Intelligence (base/mod combinations, observed ranges, sample quality and regex generator).
5. League Start Coach (structured, rule-based guidance and strategy cards; no AI/LLM dependency).

Then review the screens together for consistency in navigation, typography, spacing, borders, semantic colors, iconography and responsive behavior.

### Approval boundary

This approval confirms the visual direction only. It does **not** authorize implementation or replacement of the current application UI. Keep this brief and the roadmap as documentation; obtain explicit approval for a defined code implementation scope before changing application code.
