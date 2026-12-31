const state = { observations: [], health: null, activeView: "overview" };
const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const niceDate = (value) => { const date = new Date(value); return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" }); };
const titleCase = (value) => String(value || "other").replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
function toast(message) { const el = $("#toast"); el.textContent = message; el.classList.add("show"); window.setTimeout(() => el.classList.remove("show"), 2600); }
function setView(view) {
  const target = document.getElementById(`view-${view}`);
  if (!target) return;
  state.activeView = view;
  document.querySelectorAll(".view").forEach((el) => el.classList.toggle("active", el === target));
  document.querySelectorAll(".nav-item[data-view]").forEach((el) => el.classList.toggle("active", el.dataset.view === view));
  $("#breadcrumb-current").textContent = titleCase(view === "overview" ? "Overview" : view);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function renderObservationRow(item) {
  const price = item.divine_value ?? item.price_amount;
  const currency = item.divine_value != null ? "DIV" : item.price_currency;
  return `<div class="observation-row"><div><div class="observation-name">${escapeHtml(item.item_name)}</div><div class="observation-meta">${escapeHtml(item.league)} · ${escapeHtml(item.source)} · ${niceDate(item.observed_at)}</div></div><div><div class="observation-price">${Number(price).toLocaleString(undefined,{maximumFractionDigits:2})} ${escapeHtml(currency)}</div><div class="observation-kind">${escapeHtml(titleCase(item.price_kind))}</div></div></div>`;
}
function filteredObservations() {
  const query = ($("#market-search")?.value || "").trim().toLowerCase();
  const category = $("#category-filter")?.value || "";
  const kind = $("#kind-filter")?.value || "";
  return state.observations.filter((item) => (!query || [item.item_name,item.source,item.league].some((value) => String(value || "").toLowerCase().includes(query))) && (!category || item.category === category) && (!kind || item.price_kind === kind));
}
function renderMarket() {
  const items = filteredObservations();
  $("#market-result-count").textContent = `${items.length} observation${items.length === 1 ? "" : "s"} · ${state.observations.length} total stored`;
  $("#market-rows").innerHTML = items.length ? items.map((item) => {
    const price = item.divine_value ?? item.price_amount;
    const currency = item.divine_value != null ? "DIV" : item.price_currency;
    return `<tr><td>${escapeHtml(item.item_name)}</td><td>${escapeHtml(titleCase(item.category))}</td><td>${Number(price).toLocaleString(undefined,{maximumFractionDigits:2})} ${escapeHtml(currency)}</td><td><span class="type-pill ${escapeHtml(item.price_kind)}">${escapeHtml(titleCase(item.price_kind))}</span></td><td>${escapeHtml(item.league)}</td><td>${escapeHtml(item.source)}</td><td>${escapeHtml(niceDate(item.observed_at))}</td></tr>`;
  }).join("") : '<tr><td colspan="7" class="table-empty">No matching observations. Connect a market source to start collecting real prices.</td></tr>';
}
function renderData() {
  $("#stat-observations").textContent = Number(state.health?.observations ?? state.observations.length).toLocaleString();
  $("#sidebar-version").textContent = state.health?.version || "—";
  $("#settings-version").textContent = state.health?.version || "—";
  $("#settings-observations").textContent = String(state.health?.observations ?? state.observations.length);
  $("#settings-status").textContent = state.health?.status === "ok" ? "Connected" : "Unavailable";
  $("#connection-label").textContent = state.health?.status === "ok" ? "Engine connected" : "Local terminal";
  $("#connection-detail").textContent = state.health?.status === "ok" ? "API responding normally" : "Waiting for backend";
  $("#recent-observations").innerHTML = state.observations.length ? state.observations.slice(0,5).map(renderObservationRow).join("") : '<div class="empty-state"><div class="empty-glyph">⌕</div><strong>Your market feed is waiting</strong><p>Once a data source is connected, recent listings and price observations will appear here.</p><button class="button button-secondary" data-open-view="sources">Configure data sources</button></div>';
  renderMarket();
}
async function refreshData() {
  const button = $("#refresh-button"); button.classList.add("spinning");
  try {
    const [healthResponse, marketResponse] = await Promise.all([fetch("/api/health"), fetch("/api/market/observations?limit=500")]);
    if (!healthResponse.ok || !marketResponse.ok) throw new Error("The local API returned an error.");
    state.health = await healthResponse.json(); state.observations = await marketResponse.json(); renderData();
  } catch (error) {
    $("#connection-detail").textContent = "Could not reach local API";
    toast("Could not refresh local market data.");
  } finally { button.classList.remove("spinning"); }
}
document.addEventListener("click", (event) => {
  const nav = event.target.closest("[data-view]"); if (nav) setView(nav.dataset.view);
  const open = event.target.closest("[data-open-view]"); if (open) setView(open.dataset.openView);
  const category = event.target.closest("[data-category]"); if (category) { $("#category-filter").value = category.dataset.category; setView("market"); renderMarket(); }
});
["#market-search","#category-filter","#kind-filter"].forEach((selector) => $(selector)?.addEventListener(selector === "#market-search" ? "input" : "change", renderMarket));
$("#refresh-button").addEventListener("click", refreshData);
refreshData();
window.setInterval(refreshData, 60000);