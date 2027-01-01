(function (root) {
  "use strict";

  const escapeHtml = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[char]);

  const niceDate = (value) => {
    if (value == null || value === "") return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? "—"
      : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  };

  const titleCase = (value) =>
    String(value || "other")
      .replaceAll("_", " ")
      .replace(/\b\w/g, (letter) => letter.toUpperCase());

  const freshnessLabel = (item, now = Date.now()) => {
    const observed = new Date(item?.observed_at).getTime();
    if (!Number.isFinite(observed)) return "Unknown";
    const age = Math.max(0, now - observed);
    if (age <= 60 * 60 * 1000) return "Fresh";
    if (age <= 24 * 60 * 60 * 1000) return "Aging";
    return "Stale";
  };

  const observationKey = (item) =>
    [item.source, item.source_id || "", item.item_name, item.league, item.observed_at]
      .join("|")
      .toLowerCase();

  const readJsonResponse = async (response, context = "API request") => {
    const status = Number(response?.status || 0);
    const contentType = response?.headers?.get?.("content-type") || "unknown content type";
    let body;
    try {
      body = await response.text();
    } catch (error) {
      throw new Error(`${context}: could not read server response (HTTP ${status || "unknown"}).`);
    }
    if (!body && status === 204) return {};
    try {
      return JSON.parse(body);
    } catch (error) {
      const preview = String(body || "<empty response>").replace(/\s+/g, " ").slice(0, 120);
      throw new Error(`${context}: server returned invalid JSON (HTTP ${status || "unknown"}, ${contentType}). Response: ${preview}`);
    }
  };


  const buildOpportunityFeed = ({ scanner = [], currencyPulse = [], exchangeMatrix = {}, filter = "all" } = {}) => {
    const opportunities = [];
    for (const [scannerIndex, row] of scanner.entries()) {
      if (!["listing", "completed_trade"].includes(row.price_kind)) continue;
      opportunities.push({
        id: ["item", row.item_name, row.source, row.league, row.price_kind, row.observed_at].join(":"),
        kind: "item", title: String(row.item_name || "Unknown item"),
        subtitle: [row.item_base, row.item_family, row.tier == null ? "" : "T" + row.tier, row.league].filter(Boolean).join(" · "),
        action: String(row.action || "WATCH"), signal: String(row.signal || "neutral"),
        price: Number(row.current_price_divine), reference: Number(row.historical_median_divine),
        quote: "DIV", deltaPct: Number(row.deviation_pct), confidence: String(row.confidence || "low"),
        quality: Number(row.quality_score || 0), samples: Number(row.history_samples || 0),
        source: String(row.source || "Unknown source"), priceKind: String(row.price_kind),
        ageHours: Number(row.data_age_hours), observedAt: row.observed_at || null,
        mods: Array.isArray(row.mods) ? row.mods : [],
        scannerIndex,
        priceAmount: Number(row.current_price_amount),
        priceCurrency: String(row.price_currency || ""),
        itemBase: String(row.item_base || ""),
        itemFamily: String(row.item_family || "equipment"),
        tier: row.tier == null ? null : Number(row.tier),
        league: String(row.league || ""),
        canReview: row.price_kind === "listing" && Number(row.current_price_amount) > 0 && Boolean(row.item_base && row.league),
      });
    }
    const pulseLabels = {
      buy_watch: "BUY WATCH", sell_watch: "SELL WATCH",
      wait_for_stabilization: "WAIT · FALLING", rally_watch: "RALLY · HOLD",
      momentum_up: "MOMENTUM UP", momentum_down: "MOMENTUM DOWN",
    };
    for (const row of currencyPulse) {
      if (!row || row.signal === "neutral" || !Number.isFinite(Number(row.price))) continue;
      opportunities.push({
        id: ["currency", row.item_name, row.source, row.league, row.quote_currency, row.observed_at].join(":"),
        kind: "currency", title: String(row.item_name || "Unknown currency"),
        subtitle: [row.exchange_type || "Currency", row.league].filter(Boolean).join(" · "), action: pulseLabels[row.signal] || "WATCH",
        signal: String(row.signal), price: Number(row.price), reference: null,
        quote: String(row.quote_currency || ""), deltaPct: Number(row.deviation_pct || 0),
        momentumPct: row.momentum_pct == null ? null : Number(row.momentum_pct),
        confidence: String(row.confidence || "low"), quality: 0, samples: Number(row.sample_count || 0),
        source: String(row.source || "Unknown source"), priceKind: "listing",
        league: String(row.league || ""),
        ageHours: Number(row.age_hours), observedAt: row.observed_at || null,
      });
    }
    for (const pair of (exchangeMatrix?.pairs || [])) {
      if (!Number.isFinite(Number(pair.rate)) || Number(pair.rate) <= 0) continue;
      opportunities.push({
        id: ["exchange", pair.from_currency, pair.to_currency, pair.source, pair.league, pair.quote_currency, pair.observed_at].join(":"),
        kind: "exchange", title: String(pair.from_currency) + " → " + String(pair.to_currency),
        subtitle: ["Indicative rate · quote basis " + String(pair.quote_currency || "unknown"), pair.league].filter(Boolean).join(" · "),
        action: "EXCHANGE WATCH", signal: "indicative", price: Number(pair.rate),
        reference: null, quote: "per 1 " + String(pair.from_currency), deltaPct: null,
        confidence: String(pair.confidence || "low"), quality: 0, samples: Number(pair.sample_count || 0),
        source: String(pair.source || "Unknown source"), priceKind: String(pair.price_kind || "listing"), league: String(pair.league || ""),
        ageHours: Number(pair.age_hours), observedAt: pair.observed_at || null,
      });
    }
    const filtered = filter === "all" ? opportunities : opportunities.filter((item) => item.kind === filter);
    const rank = { high: 3, medium: 2, low: 1 };
    return filtered.sort((left, right) =>
      (rank[right.confidence] || 0) - (rank[left.confidence] || 0)
      || right.quality - left.quality || right.samples - left.samples
      || String(left.title).localeCompare(String(right.title))
    );
  };

  const syncResultSummary = (result) => {
    const errors = result?.category_errors && typeof result.category_errors === "object"
      ? result.category_errors
      : {};
    const failedCategories = Object.keys(errors);
    const league = String(result?.league || "unknown league");
    const count = Number(result?.market_observations_added || 0);
    const status = failedCategories.length
      ? `PARTIAL SYNC · ${failedCategories.length} CATEGORIES FAILED · ${league}`
      : `SYNCED · ${league} · ${count} ITEMS`;
    const details = failedCategories.map((category) => `${category}: ${errors[category]}`);
    const message = failedCategories.length
      ? `Imported ${count} snapshots; failed categories: ${failedCategories.join(", ")}.`
      : `Imported ${count} poe.ninja market observations.`;
    return { status, details, message, partial: failedCategories.length > 0 };
  };


  const portfolioGuardrailSummary = (paper) => {
    const risk = paper?.risk_settings || { max_invested_divine: 75, reserve_mode: "amount", reserve_value: 25 };
    const summary = paper?.summary || {};
    const deployed = Number(summary.deployed_divine || 0);
    const maxInvested = Number(risk.max_invested_divine || 0);
    const equity = summary.equity_at_cost_divine == null ? null : Number(summary.equity_at_cost_divine);
    const cash = summary.cash_divine == null ? null : Number(summary.cash_divine);
    const reserve = risk.reserve_mode === "percent" ? (equity == null ? null : equity * Number(risk.reserve_value || 0) / 100) : Number(risk.reserve_value || 0);
    const percent = (value, total) => total > 0 ? Math.max(0, Math.min(100, value / total * 100)) : 0;
    return { initialized: Boolean(paper?.initialized), equity, cash, deployed, maxInvested, requiredReserve: reserve,
      deployedPctOfEquity: equity == null ? 0 : percent(deployed, equity), deployedPctOfLimit: percent(deployed, maxInvested),
      reserveCoveragePct: cash == null || reserve == null ? null : percent(cash, reserve) };
  };

  const alertPriceLabel = (entry) => {
    if (entry?.price_divine != null && Number.isFinite(Number(entry.price_divine))) return Number(entry.price_divine).toFixed(2) + " DIV";
    if (entry?.price_amount != null && entry?.price_currency) return Number(entry.price_amount).toLocaleString() + " " + String(entry.price_currency) + " (not normalized)";
    return "Price unavailable";
  };

  const workerStatusLabel = (worker) => {
    const state = String(worker?.state || "unknown").replaceAll("_", " ").toUpperCase();
    const errors = worker?.last_result?.category_errors;
    const failedCount = errors && typeof errors === "object" ? Object.keys(errors).length : 0;
    return worker?.state === "partial"
      ? `${state} · ${failedCount} ${failedCount === 1 ? "CATEGORY" : "CATEGORIES"} FAILED`
      : state;
  };

  const experiencePresentation = (settings) => ({
    mode: settings?.experience_mode === "pro" ? "pro" : "guided",
    leagueStartGuideEnabled: settings?.league_start_guide_enabled !== false,
  });

  const api = Object.freeze({ escapeHtml, niceDate, titleCase, freshnessLabel, observationKey, readJsonResponse, syncResultSummary, buildOpportunityFeed, portfolioGuardrailSummary, alertPriceLabel, workerStatusLabel, experiencePresentation });
  root.PoeMarketUI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(globalThis);
