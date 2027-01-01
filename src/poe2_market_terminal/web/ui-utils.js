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

  const api = Object.freeze({ escapeHtml, niceDate, titleCase, freshnessLabel, observationKey });
  root.PoeMarketUI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(globalThis);
