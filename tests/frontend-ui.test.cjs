const test = require("node:test");
const assert = require("node:assert/strict");

const {
  escapeHtml,
  niceDate,
  titleCase,
  freshnessLabel,
  observationKey,
  readJsonResponse,
  syncResultSummary,
  portfolioGuardrailSummary,
  experiencePresentation,
  alertPriceLabel,
  workerStatusLabel,
} = require("../src/poe2_market_terminal/web/ui-utils.js");

test("escapeHtml encodes every HTML-sensitive character and handles nullish values", () => {
  assert.equal(escapeHtml(`<&>"'`), "&lt;&amp;&gt;&quot;&#39;");
  assert.equal(escapeHtml(null), "");
  assert.equal(escapeHtml(undefined), "");
  assert.equal(escapeHtml(42), "42");
});

test("titleCase normalizes underscore-separated labels without changing empty fallback", () => {
  assert.equal(titleCase("completed_trade"), "Completed Trade");
  assert.equal(titleCase("waystone_tier"), "Waystone Tier");
  assert.equal(titleCase(""), "Other");
  assert.equal(titleCase(null), "Other");
});

test("niceDate returns a safe placeholder for invalid timestamps", () => {
  assert.equal(niceDate("not-a-date"), "—");
  assert.equal(niceDate(null), "—");
  assert.notEqual(niceDate("2027-01-01T00:00:00.000Z"), "—");
});

test("freshnessLabel classifies exact age boundaries and future observations", () => {
  const now = Date.parse("2027-01-01T00:00:00.000Z");
  const itemAt = (age) => ({ observed_at: new Date(now - age).toISOString() });

  assert.equal(freshnessLabel(itemAt(0), now), "Fresh");
  assert.equal(freshnessLabel(itemAt(60 * 60 * 1000), now), "Fresh");
  assert.equal(freshnessLabel(itemAt(60 * 60 * 1000 + 1), now), "Aging");
  assert.equal(freshnessLabel(itemAt(24 * 60 * 60 * 1000), now), "Aging");
  assert.equal(freshnessLabel(itemAt(24 * 60 * 60 * 1000 + 1), now), "Stale");
  assert.equal(freshnessLabel(itemAt(-60_000), now), "Fresh");
  assert.equal(freshnessLabel({ observed_at: "invalid" }, now), "Unknown");
  assert.equal(freshnessLabel(null, now), "Unknown");
});

test("observationKey is case-insensitive but distinguishes source, source ID and league", () => {
  const base = {
    source: "Feed A",
    source_id: "listing-1",
    item_name: "Expert Bow",
    league: "Standard",
    observed_at: "2027-01-01T00:00:00.000Z",
  };
  assert.equal(observationKey(base), observationKey({
    ...base,
    source: "feed a",
    item_name: "expert bow",
    league: "standard",
  }));
  assert.notEqual(observationKey(base), observationKey({ ...base, source_id: "listing-2" }));
  assert.notEqual(observationKey(base), observationKey({ ...base, league: "Hardcore" }));
  assert.notEqual(observationKey(base), observationKey({ ...base, source: "Feed B" }));
});


test("readJsonResponse parses valid JSON independently of HTTP status", async () => {
  const response = {
    status: 200,
    headers: { get: () => "application/json" },
    text: async () => '{"league":"Standard"}',
  };
  assert.deepEqual(await readJsonResponse(response, "market sync"), { league: "Standard" });
});

test("readJsonResponse reports non-JSON server responses with status and safe preview", async () => {
  const response = {
    status: 502,
    headers: { get: () => "text/html; charset=utf-8" },
    text: async () => "<html>\n<title>Bad gateway</title>\n</html>",
  };
  await assert.rejects(
    readJsonResponse(response, "poe.ninja sync"),
    /poe\.ninja sync.*invalid JSON.*HTTP 502.*text\/html.*Bad gateway/i,
  );
});

test("readJsonResponse handles empty and malformed response bodies without leaking large payloads", async () => {
  const empty = { status: 204, headers: { get: () => null }, text: async () => "" };
  assert.deepEqual(await readJsonResponse(empty, "worker status"), {});
  const malformed = {
    status: 200,
    headers: { get: () => "application/json" },
    text: async () => "x".repeat(500),
  };
  await assert.rejects(readJsonResponse(malformed, "worker status"), (error) => {
    assert.match(error.message, /invalid JSON/);
    assert.ok(error.message.length < 260);
    return true;
  });
});


test("syncResultSummary distinguishes complete and partial imports and preserves category details", () => {
  const complete = syncResultSummary({
    league: "Standard",
    market_observations_added: 17,
    category_errors: {},
  });
  assert.equal(complete.partial, false);
  assert.equal(complete.status, "SYNCED · Standard · 17 ITEMS");
  assert.match(complete.message, /Imported 17/);
  assert.match(complete.message, /market observations/);
  assert.doesNotMatch(complete.message, /listing snapshots/);

  const partial = syncResultSummary({
    league: "Conquerors of Wraeclast",
    market_observations_added: 12,
    category_errors: {
      Breach: "HTTP 500 Internal Server Error",
      Runes: "invalid JSON",
    },
  });
  assert.equal(partial.partial, true);
  assert.equal(partial.status, "PARTIAL SYNC · 2 CATEGORIES FAILED · Conquerors of Wraeclast");
  assert.deepEqual(partial.details, [
    "Breach: HTTP 500 Internal Server Error",
    "Runes: invalid JSON",
  ]);
  assert.match(partial.message, /Breach, Runes/);
});


test("buildOpportunityFeed merges item, currency and exchange evidence without upgrading estimates", () => {
  const { buildOpportunityFeed } = require("../src/poe2_market_terminal/web/ui-utils.js");
  const feed = buildOpportunityFeed({
    scanner: [
      { item_name: "Doom Grip", item_base: "Expert Ring", item_family: "equipment", league: "Standard",
        price_amount: 8, price_currency: "Divine", mods: ["Life"], price_kind: "listing", source: "poe.ninja", current_price_divine: 8,
        current_price_amount: 8,
        historical_median_divine: 10, deviation_pct: -20, action: "BUY WATCH", signal: "below_baseline",
        confidence: "high", quality_score: 82, history_samples: 8, observed_at: "2027-01-01T00:00:00Z" },
      { item_name: "Estimated Ring", price_kind: "estimate", source: "manual", current_price_divine: 2,
        historical_median_divine: 4, deviation_pct: -50, action: "BUY WATCH", signal: "below_baseline", confidence: "high" },
    ],
    currencyPulse: [
      { item_name: "Exalted Orb", signal: "momentum_up", price: 4.2, quote_currency: "Chaos",
        deviation_pct: 8, momentum_pct: 3, confidence: "medium", sample_count: 6 },
      { item_name: "No Signal", signal: "neutral", price: 1, quote_currency: "Chaos" },
    ],
    exchangeMatrix: { pairs: [
      { from_currency: "Divine", to_currency: "Exalted", rate: 42, quote_currency: "Chaos", confidence: "low", sample_count: 4 },
      { from_currency: "Broken", to_currency: "Rate", rate: 0, quote_currency: "Chaos" },
    ] },
  });
  assert.deepEqual(feed.map((entry) => entry.kind), ["item", "currency", "exchange"]);
  assert.equal(feed[0].title, "Doom Grip");
  assert.equal(feed[0].priceKind, "listing");
  assert.equal(feed[0].priceAmount, 8);
  assert.equal(feed[0].priceCurrency, "Divine");
  assert.equal(feed[0].itemBase, "Expert Ring");
  assert.equal(feed[0].itemFamily, "equipment");
  assert.equal(feed[0].scannerIndex, 0);
  assert.equal(feed[0].canReview, true);
  assert.equal(feed[1].action, "MOMENTUM UP");
  assert.equal(feed[1].priceKind, "listing");
  assert.equal(feed[2].signal, "indicative");
  assert.match(feed[2].quote, /per 1 Divine/);
});

test("buildOpportunityFeed filters each signal family and sorts by evidence confidence", () => {
  const { buildOpportunityFeed } = require("../src/poe2_market_terminal/web/ui-utils.js");
  const input = {
    scanner: [
      { item_name: "Low quality", price_kind: "completed_trade", source: "a", current_price_divine: 1,
        historical_median_divine: 2, action: "WATCH", confidence: "low", history_samples: 4 },
      { item_name: "High quality", price_kind: "listing", source: "b", current_price_divine: 1,
        historical_median_divine: 2, action: "BUY WATCH", confidence: "high", history_samples: 5 },
    ],
    currencyPulse: [{ item_name: "Exalted", signal: "buy_watch", price: 4, confidence: "medium", sample_count: 5 }],
    exchangeMatrix: { pairs: [{ from_currency: "Chaos", to_currency: "Exalted", rate: 0.1, confidence: "low" }] },
  };
  assert.deepEqual(buildOpportunityFeed({ ...input, filter: "currency" }).map((entry) => entry.kind), ["currency"]);
  assert.deepEqual(buildOpportunityFeed({ ...input, filter: "exchange" }).map((entry) => entry.kind), ["exchange"]);
  assert.deepEqual(buildOpportunityFeed({ ...input, filter: "item" }).map((entry) => entry.title), ["High quality", "Low quality"]);
  assert.equal(buildOpportunityFeed({ ...input, filter: "unknown" }).length, 0);
});


test("portfolioGuardrailSummary reflects configured risk limits and unknown wallet values", () => {
  const summary = portfolioGuardrailSummary({
    initialized: true,
    risk_settings: { max_invested_divine: 90, reserve_mode: "percent", reserve_value: 20 },
    summary: { cash_divine: 40, deployed_divine: 60, equity_at_cost_divine: 100 },
  });
  assert.equal(summary.equity, 100);
  assert.equal(summary.deployedPctOfEquity, 60);
  assert.ok(Math.abs(summary.deployedPctOfLimit - (100 * 60 / 90)) < 1e-9);
  assert.equal(summary.requiredReserve, 20);
  assert.equal(summary.reserveCoveragePct, 100);

  const missingFx = portfolioGuardrailSummary({
    initialized: true,
    risk_settings: { max_invested_divine: 75, reserve_mode: "amount", reserve_value: 25 },
    summary: { cash_divine: null, deployed_divine: 10, equity_at_cost_divine: null },
  });
  assert.equal(missingFx.equity, null);
  assert.equal(missingFx.reserveCoveragePct, null);
  assert.equal(missingFx.requiredReserve, 25);
  assert.ok(Math.abs(missingFx.deployedPctOfLimit - (100 * 10 / 75)) < 1e-9);

  const uninitialized = portfolioGuardrailSummary(null);
  assert.equal(uninitialized.initialized, false);
  assert.equal(uninitialized.equity, null);
  assert.equal(uninitialized.maxInvested, 75);
});


test("experience preferences drive Guided/Pro presentation and optional league-start guide visibility", () => {
  assert.deepEqual(experiencePresentation({ experience_mode: "guided", league_start_guide_enabled: true }), {
    mode: "guided",
    leagueStartGuideEnabled: true,
  });
  assert.deepEqual(experiencePresentation({ experience_mode: "pro", league_start_guide_enabled: false }), {
    mode: "pro",
    leagueStartGuideEnabled: false,
  });
  assert.deepEqual(experiencePresentation({}), {
    mode: "guided",
    leagueStartGuideEnabled: true,
  });
});


test("alertPriceLabel never presents an unconverted native quote as Divine", () => {
  assert.equal(alertPriceLabel({ price_divine: 0.125 }), "0.13 DIV");
  assert.equal(alertPriceLabel({ price_divine: null, price_amount: 150, price_currency: "Chaos" }), "150 Chaos (not normalized)");
  assert.equal(alertPriceLabel({ price_divine: null, price_amount: 2, price_currency: "Exalted" }), "2 Exalted (not normalized)");
  assert.equal(alertPriceLabel({ price_divine: null }), "Price unavailable");
});


test("workerStatusLabel makes partial provider failures visible without a hover tooltip", () => {
  assert.equal(workerStatusLabel({
    state: "partial",
    last_result: { category_errors: { Breach: "HTTP 500", Delirium: "invalid JSON" } },
  }), "PARTIAL · 2 CATEGORIES FAILED");
  assert.equal(workerStatusLabel({
    state: "partial",
    last_result: { category_errors: { Currency: "HTTP 500" } },
  }), "PARTIAL · 1 CATEGORY FAILED");
  assert.equal(workerStatusLabel({ state: "idle", last_result: { category_errors: {} } }), "IDLE");
});



test("buildOpportunityFeed preserves source, league and distinct source identities", () => {
  const { buildOpportunityFeed } = require("../src/poe2_market_terminal/web/ui-utils.js");
  const feed = buildOpportunityFeed({
    currencyPulse: [
      { item_name: "Chaos Orb", signal: "buy_watch", price: 8, quote_currency: "Divine",
        source: "poe.ninja", league: "Standard", observed_at: "2027-01-01T00:00:00Z", age_hours: 1 },
      { item_name: "Chaos Orb", signal: "buy_watch", price: 9, quote_currency: "Divine",
        source: "manual", league: "Standard", observed_at: "2027-01-01T00:00:00Z", age_hours: 1 },
    ],
    exchangeMatrix: { pairs: [
      { from_currency: "Divine", to_currency: "Chaos", rate: 100, quote_currency: "Chaos",
        source: "poe.ninja", league: "Standard", price_kind: "listing", age_hours: 2 },
    ] },
  });
  assert.equal(feed.length, 3);
  assert.equal(feed[0].source, "poe.ninja");
  assert.equal(feed[1].source, "manual");
  assert.notEqual(feed[0].id, feed[1].id);
  assert.equal(feed[0].league, "Standard");
  assert.equal(feed[0].ageHours, 1);
  assert.equal(feed[2].source, "poe.ninja");
  assert.equal(feed[2].league, "Standard");
  assert.equal(feed[2].ageHours, 2);
});
