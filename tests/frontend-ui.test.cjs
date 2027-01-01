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
