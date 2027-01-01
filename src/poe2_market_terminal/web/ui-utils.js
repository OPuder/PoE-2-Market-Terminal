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

  const api = Object.freeze({ escapeHtml, niceDate, titleCase, freshnessLabel, observationKey, readJsonResponse, syncResultSummary });
  root.PoeMarketUI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(globalThis);
