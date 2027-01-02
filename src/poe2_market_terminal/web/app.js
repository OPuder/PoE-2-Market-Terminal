const state = { observations: [], modValuations: [], scanner: [], currencyPulse: [], exchangeMatrix: null, marketRegime: null, priceScenarios: null, health: null, profile: null, paper: null, settings: null, savedCraftingRecipes: [], researchQueue: [], researchSuggestions: [], alerts: [], alertEvents: [], alertEventsLoaded: false, alertUnreadCount: 0, selectedObservation: null, comparison: [], activeView: "overview", lastSync: null, scannerError: null };
const $ = (selector) => document.querySelector(selector);
const { escapeHtml, niceDate, titleCase, freshnessLabel, observationKey, readJsonResponse, syncResultSummary, buildOpportunityFeed, portfolioGuardrailSummary, alertPriceLabel, workerStatusLabel, experiencePresentation } = window.PoeMarketUI;
function toast(message) { const el = $("#toast"); if (!el) return; el.textContent = message; el.classList.add("show"); window.setTimeout(() => el.classList.remove("show"), 2600); }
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
  return `<div class="observation-row"><div><div class="observation-name">${escapeHtml(item.item_name)}</div><div class="observation-meta">${escapeHtml(titleCase(item.exchange_type || item.category))} · ${escapeHtml(item.league)} · ${escapeHtml(item.source)} · ${niceDate(item.observed_at)}</div></div><div><div class="observation-price">${Number(price).toLocaleString(undefined,{maximumFractionDigits:2})} ${escapeHtml(currency)}</div><div class="observation-kind">${escapeHtml(titleCase(item.price_kind))}</div></div></div>`;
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
    const index = state.observations.indexOf(item);
    const price = item.divine_value ?? item.price_amount;
    const currency = item.divine_value != null ? "DIV" : item.price_currency;
    return `<tr tabindex="0" role="button" aria-label="Inspect ${escapeHtml(item.item_name)}" data-preview-index="${index}"><td>${escapeHtml(item.item_name)}</td><td>${escapeHtml(titleCase(item.exchange_type || item.category))}</td><td>${Number(price).toLocaleString(undefined,{maximumFractionDigits:2})} ${escapeHtml(currency)}</td><td><span class="type-pill ${escapeHtml(item.price_kind)}">${escapeHtml(titleCase(item.price_kind))}</span></td><td>${escapeHtml(item.league)}</td><td>${escapeHtml(item.source)}</td><td>${escapeHtml(niceDate(item.observed_at))}</td></tr>`;
  }).join("") : '<tr><td colspan="7" class="table-empty">No matching observations. Sync a supported market source to start collecting real prices.</td></tr>';
}
function exactComboFor(item) {
  const name = String(item?.item_name || "").trim().toLowerCase();
  return state.modValuations.find((combo) => String(combo.item_name || "").trim().toLowerCase() === name) || null;
}
function renderItemPreview(index) {
  const item = state.observations[index];
  if (!item) return;
  state.selectedObservation = item;
  const combo = exactComboFor(item);
  const panel = $("#market-item-preview");
  const price = item.divine_value != null
    ? `${Number(item.divine_value).toFixed(2)} DIV`
    : `${Number(item.price_amount).toLocaleString(undefined,{maximumFractionDigits:2})} ${escapeHtml(item.price_currency)}`;
  const mods = combo?.mods?.length
    ? `<div class="preview-mods">${combo.mods.map((mod) => `<span>${escapeHtml(mod)}</span>`).join("")}</div>`
    : `<p class="settings-help">No exact modifier-combination record is stored for this item yet.</p>`;
  $("#market-preview-title").textContent = item.item_name;
  $("#market-preview-subtitle").textContent = `${titleCase(item.exchange_type || item.category)} · ${item.league} · ${titleCase(item.price_kind)}`;
  $("#market-preview-content").innerHTML = `
    <div class="preview-metrics">
      <div><span>Observed price</span><strong>${price}</strong></div>
      <div><span>Price type</span><strong>${escapeHtml(titleCase(item.price_kind))}</strong></div>
      <div><span>Data freshness</span><strong class="freshness-${freshnessLabel(item).toLowerCase()}">${freshnessLabel(item)}</strong></div>
      <div><span>League</span><strong>${escapeHtml(item.league)}</strong></div>
    </div>
    <div class="preview-details">
      <div><span>Source</span><b>${escapeHtml(item.source)}</b></div>
      <div><span>Observed</span><b>${escapeHtml(niceDate(item.observed_at))}</b></div>
      <div><span>Quote currency</span><b>${escapeHtml(item.price_currency)}</b></div>
      <div><span>Divine value</span><b>${item.divine_value == null ? "Unavailable" : `${Number(item.divine_value).toFixed(3)} DIV`}</b></div>
      ${combo ? `<div><span>Item base</span><b>${escapeHtml(combo.item_base)}</b></div><div><span>Item family / tier</span><b>${escapeHtml(combo.item_family || "—")} · ${combo.tier == null ? "—" : escapeHtml(combo.tier)}</b></div><div><span>Exact combo samples</span><b>${escapeHtml(combo.sample_count)}</b></div><div><span>Combo median</span><b>${combo.median_divine == null ? "Unavailable" : `${Number(combo.median_divine).toFixed(2)} DIV`}</b></div>` : ""}
    </div>
    <div class="preview-mod-section"><h4>Recorded modifiers</h4>${mods}</div>
    ${combo ? `<p class="settings-help">Combo range: ${combo.min_divine == null ? "Unavailable" : Number(combo.min_divine).toFixed(2) + " DIV"} – ${combo.max_divine == null ? "Unavailable" : Number(combo.max_divine).toFixed(2) + " DIV"} · latest source: ${escapeHtml(combo.latest_source || "Unknown")} · ${escapeHtml(niceDate(combo.latest_observed_at))}</p>` : ""}
    <p class="settings-help">A listing is an asking price, not proof of a completed sale. Missing values are intentionally left unavailable.</p>`;
  $("#market-preview-compare").disabled = false;
  $("#market-preview-compare").textContent = state.comparison.some((entry) => observationKey(entry.item) === observationKey(item)) ? "Already comparing" : "Add to compare";
  panel.hidden = false;
}
function addSelectedToCompare() {
  const item = state.selectedObservation;
  if (!item) return;
  if (state.comparison.some((entry) => observationKey(entry.item) === observationKey(item))) {
    toast("This observation is already in the comparison.");
    return;
  }
  if (state.comparison.length >= 4) {
    toast("The comparison tray supports up to four items.");
    return;
  }
  state.comparison.push({item, combo: exactComboFor(item)});
  renderCompare();
  $("#market-preview-compare").textContent = "Added to compare";
  toast("Item added to comparison.");
}
function renderCompare() {
  const panel = $("#market-compare-panel");
  if (!state.comparison.length) { panel.hidden = true; return; }
  panel.hidden = false;
  $("#market-compare-count").textContent = `${state.comparison.length} of 4 items · add at least 2 for a side-by-side comparison.`;
  const fields = [
    ["Base", (entry) => entry.combo?.item_base || "Unavailable"],
    ["Category / family", (entry) => `${titleCase(entry.item.category)}${entry.combo?.item_family ? " / " + entry.combo.item_family : ""}`],
    ["Tier", (entry) => entry.combo?.tier ?? "Unavailable"],
    ["Modifiers", (entry) => entry.combo?.mods?.join(" · ") || "No exact combo stored"],
    ["Observed price", (entry) => entry.item.divine_value != null ? `${Number(entry.item.divine_value).toFixed(2)} DIV` : `${entry.item.price_amount} ${entry.item.price_currency}`],
    ["Price type", (entry) => titleCase(entry.item.price_kind)],
    ["Combo median", (entry) => entry.combo?.median_divine == null ? "Unavailable" : `${Number(entry.combo.median_divine).toFixed(2)} DIV`],
    ["Samples", (entry) => entry.combo?.sample_count ?? "Unavailable"],
    ["League", (entry) => entry.item.league],
    ["Source", (entry) => entry.item.source],
    ["Observed", (entry) => niceDate(entry.item.observed_at)],
    ["Freshness", (entry) => freshnessLabel(entry.item)],
  ];
  const headings = state.comparison.map((entry, index) => `<th>${escapeHtml(entry.item.item_name)}<button type="button" class="compare-remove" data-remove-compare="${index}" aria-label="Remove ${escapeHtml(entry.item.item_name)}">×</button></th>`).join("");
  const rows = fields.map(([label, getter]) => `<tr><th>${escapeHtml(label)}</th>${state.comparison.map((entry) => `<td>${escapeHtml(getter(entry))}</td>`).join("")}</tr>`).join("");
  $("#market-compare-content").innerHTML = `<table class="comparison-table"><thead><tr><th>DETAIL</th>${headings}</tr></thead><tbody>${rows}</tbody></table>`;
}

function renderOpportunityCockpit() {
  const filter = $("#opportunity-filter")?.value || "all";
  const all = buildOpportunityFeed({ scanner: state.scanner, currencyPulse: state.currencyPulse, exchangeMatrix: state.exchangeMatrix });
  const feed = filter === "all" ? all : all.filter((entry) => entry.kind === filter);
  const counts = {
    item: all.filter((entry) => entry.kind === "item").length,
    currency: all.filter((entry) => entry.kind === "currency").length,
    exchange: all.filter((entry) => entry.kind === "exchange").length,
  };
  $("#opportunity-item-count").textContent = String(counts.item);
  $("#opportunity-currency-count").textContent = String(counts.currency);
  $("#opportunity-exchange-count").textContent = String(counts.exchange);
  $("#opportunity-summary").textContent = feed.length + " research candidates · " + all.length + " total signals";
  const scenarios = state.priceScenarios || {};
  const scenarioRows = $('#scenario-rows');
  const scenarioCount = $('#scenario-count');
  if (scenarioRows && scenarioCount) {
    const rows = scenarios.scenarios || [];
    scenarioCount.textContent = rows.length ? rows.length + ' QUALIFIED SERIES' : 'NO QUALIFIED HISTORY';
    scenarioRows.innerHTML = rows.length ? rows.map((row) => {
      const signed = (value) => (Number(value) > 0 ? '+' : '') + Number(value).toFixed(1) + '%';
      return '<tr><td><strong>' + escapeHtml(row.item_name) + '</strong><small>' + escapeHtml(row.source) + ' · ' + escapeHtml(row.quote_currency) + '</small></td>' +
        '<td>' + escapeHtml(titleCase(row.price_kind)) + '</td><td>' + signed(row.median_change_pct) + '</td>' +
        '<td>' + signed(row.p10_change_pct) + ' – ' + signed(row.p90_change_pct) + '</td>' +
        '<td>' + signed(row.worst_observed_change_pct) + ' / ' + signed(row.best_observed_change_pct) + '</td>' +
        '<td>' + Number(row.change_intervals) + '</td><td>' + Number(row.history_span_hours).toFixed(1) + ' h</td></tr>';
    }).join('') : '<tr><td colspan="7" class="table-empty">Not enough fresh, comparable observations for historical ranges.</td></tr>';
    $('#scenario-method').textContent = scenarios.method || 'Historical distribution only. No forward return, probability or fixed-time forecast is inferred.';
  }
  const regime = state.marketRegime || {};
  const labels = { broad_uptrend: "Broad upward market", broad_downtrend: "Broad downward market", mixed: "Mixed / sideways market", insufficient: "Insufficient reliable history" };
  $("#opportunity-regime").textContent = "Market context: " + (labels[regime.status] || "Unavailable") + " · " + (regime.tracked_assets || 0) + " tracked series";
  $("#opportunity-status").textContent = state.scannerError
    ? "Scanner unavailable · " + state.scannerError
    : feed.length
      ? "Showing " + feed.length + " ranked candidates · sorted by confidence, evidence quality and sample count."
      : "No candidates match this filter. Collect more comparable observations or choose another signal type.";
  $("#opportunity-cards").innerHTML = feed.length ? feed.slice(0, 60).map((entry) => {
    const kindLabel = { item: "ITEM DEVIATION", currency: "CURRENCY MOMENTUM", exchange: "EXCHANGE CROSS-RATE" }[entry.kind];
    const price = Number.isFinite(entry.price) ? entry.price.toLocaleString(undefined, {maximumFractionDigits: 4}) + " " + escapeHtml(entry.quote) : "Unavailable";
    const delta = entry.deltaPct == null ? "No comparable baseline" : (entry.deltaPct > 0 ? "+" : "") + entry.deltaPct.toFixed(1) + "% vs baseline";
    const age = Number.isFinite(entry.ageHours) ? entry.ageHours.toFixed(1) + "h old" : "Age unavailable";
    const secondary = entry.kind === "item" && Number.isFinite(entry.reference)
      ? "Median " + entry.reference.toFixed(2) + " DIV · " + entry.samples + " samples"
      : entry.kind === "currency" && entry.momentumPct != null
        ? "Momentum " + (entry.momentumPct > 0 ? "+" : "") + entry.momentumPct.toFixed(1) + "% · " + entry.samples + " snapshots"
        : entry.samples + " snapshots · " + entry.confidence + " confidence";
    const action = entry.kind === "item"
      ? '<button class="button button-secondary" type="button" data-opportunity-market="' + escapeHtml(entry.title) + '">Inspect market</button>' + (entry.canReview ? '<button class="button button-secondary" type="button" data-opportunity-review="' + entry.scannerIndex + '">Review candidate ↗</button>' : '')
      : '<button class="button button-secondary" type="button" data-open-view="market">Explore market</button>';
    return '<article class="opportunity-card opportunity-' + entry.kind + '">' +
      '<div class="opportunity-card-top"><span>' + kindLabel + '</span><b>' + escapeHtml(entry.action) + '</b></div>' +
      '<h3>' + escapeHtml(entry.title) + '</h3><p class="opportunity-subtitle">' + escapeHtml(entry.subtitle) + '</p>' +
      '<div class="opportunity-price">' + price + '</div><div class="opportunity-delta">' + escapeHtml(delta) + '</div>' +
      '<div class="opportunity-evidence"><span>' + escapeHtml(secondary) + '</span><span>' + escapeHtml(entry.priceKind.replaceAll("_", " ")) + ' · ' + escapeHtml(entry.source) + '</span><span>' + escapeHtml(age) + ' · ' + escapeHtml(entry.observedAt ? niceDate(entry.observedAt) : "timestamp unavailable") + '</span></div>' +
      '<div class="opportunity-card-actions">' + action + '<button class="text-button" type="button" data-opportunity-price-check>Manual price check ↗</button></div></article>';
  }).join("") : '<div class="empty-state"><strong>No matching research candidates</strong><p>Signals need comparable stored history. No price, trade or profit is inferred when evidence is missing.</p></div>';
}
async function loadOpportunityCockpit() {
  $("#opportunity-status").textContent = "Refreshing scanner candidates…";
  try {
    await loadScanner();
    renderOpportunityCockpit();
  } catch (error) {
    $("#opportunity-status").textContent = String(error.message || "Opportunity feed unavailable.");
  }
}

function renderScanner() {
  const rows = state.scanner || [];
  const below = rows.filter((row) => row.signal === "below_baseline").length;
  const above = rows.length - below;
  $("#scanner-count").textContent = String(rows.length);
  $("#scanner-discount-count").textContent = String(below);
  $("#scanner-premium-count").textContent = String(above);
  $("#scanner-status").textContent = rows.length
    ? `${rows.length} candidates · ranked by evidence quality, freshness and available volume`
    : "No qualifying deviations yet. More hourly snapshots improve the baseline.";
  $("#scanner-rows").innerHTML = rows.length ? rows.map((row, index) => {
    const isDiscount = row.signal === "below_baseline";
    const deviation = Number(row.deviation_pct);
    const identity = [row.item_base, row.item_family, row.tier == null ? "" : `T${row.tier}`].filter(Boolean).join(" · ");
    const mods = row.mods?.length ? `<small class="table-subline">${row.mods.map(escapeHtml).join(" · ")}</small>` : "";
    const volume = row.reported_volume_primary == null ? "Volume unavailable" : `Reported volume ${Number(row.reported_volume_primary).toFixed(1)}`;
    return `<tr><td>${escapeHtml(row.item_name)}<small class="table-subline">${escapeHtml(identity || row.category)} · ${escapeHtml(row.league)}</small>${mods}</td><td class="value-cell">${Number(row.current_price_divine).toFixed(2)} DIV</td><td>${Number(row.historical_median_divine).toFixed(2)} DIV<small class="table-subline">Gap: ${Number(row.potential_discount_divine).toFixed(2)} DIV</small></td><td><span class="type-pill ${isDiscount ? "completed_trade" : "estimate"}">${deviation > 0 ? "+" : ""}${deviation.toFixed(1)}%</span></td><td>${row.history_samples}<small class="table-subline">MAD ${Number(row.median_absolute_deviation_pct).toFixed(1)}%</small></td><td><b>${escapeHtml(row.action)}</b><small class="table-subline">${row.quality_score}/100 · ${escapeHtml(titleCase(row.confidence))}</small></td><td>${escapeHtml(titleCase(row.price_kind))}<small class="table-subline">${escapeHtml(row.source)} · ${Number(row.data_age_hours).toFixed(1)}h old</small><small class="table-subline">${escapeHtml(volume)}</small></td><td>${row.price_kind === "listing" && Number(row.current_price_amount) > 0 && row.item_base ? `<button class="button button-secondary" type="button" data-scanner-review="${index}">Review candidate ↗</button>` : "<span class='optional-label'>Reference only</span>"}</td></tr>`;
  }).join("") : '<tr><td colspan="8" class="table-empty">No price deviations meet the selected threshold. Keep collecting snapshots or lower the threshold.</td></tr>';
}
async function loadScanner() {
  const threshold = Number($("#scanner-threshold")?.value || 15);
  state.scannerError = null;
  $("#scanner-status").textContent = "Scanning stored price history…";
  try {
    const response = await fetch(`/api/scanner/opportunities?min_deviation_pct=${threshold}&limit=100`);
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Scanner request failed.");
    state.scanner = result.opportunities || [];
    renderScanner();
  } catch (error) {
    state.scanner = [];
    state.scannerError = String(error.message || "Scanner unavailable.");
    renderScanner();
    renderOpportunityCockpit();
    $("#scanner-status").textContent = state.scannerError;
  }
}
function renderMods() {
  const rows = state.modValuations;
  $("#mod-observation-count").textContent = `${rows.reduce((sum,row) => sum + Number(row.sample_count || 0),0)} observations · ${rows.length} combinations`;
  $("#mod-valuation-rows").innerHTML = rows.length ? rows.map((row) => {
    const median = row.median_divine != null ? `${Number(row.median_divine).toFixed(2)} DIV` : row.median_price != null ? `${Number(row.median_price).toFixed(2)} ${escapeHtml(row.price_currency)}` : "—";
    const low = row.min_divine != null ? row.min_divine : row.min_price;
    const high = row.max_divine != null ? row.max_divine : row.max_price;
    const unit = row.median_divine != null ? " DIV" : ` ${escapeHtml(row.price_currency)}`;
    const premium = row.premium_vs_base_divine == null ? "—" : `${Number(row.premium_vs_base_divine) >= 0 ? "+" : ""}${Number(row.premium_vs_base_divine).toFixed(2)} DIV`;
    return `<tr><td>${escapeHtml(row.item_base)}<small class="table-subline">${escapeHtml(titleCase(row.item_family || "equipment"))} · Tier ${row.tier ?? "—"} · ${escapeHtml(row.league)} · ${escapeHtml(row.price_kind)}</small></td><td><div class="mod-combo">${row.mods.length ? row.mods.map(mod => `<span>${escapeHtml(mod)}</span>`).join("") : "<span>Base only</span>"}</div></td><td class="value-cell">${median}</td><td>${Number(low).toFixed(2)}–${Number(high).toFixed(2)}${unit}</td><td>${row.sample_count}</td><td class="premium-positive">${premium}</td><td>${escapeHtml(row.latest_source)}<small class="table-subline">${escapeHtml(niceDate(row.latest_observed_at))}</small></td><td>${["tablet","waystone"].includes(row.item_family) ? `<button class="button button-secondary queue-combo-button" type="button" data-queue-payload="${escapeHtml(JSON.stringify({item_family:row.item_family,item_base:row.item_base,tier:row.tier,mods:row.mods,league:row.league,priority:row.sample_count < 3 ? 80 : 50,reason:"mod_combo_review"}))}">Queue</button>` : "—"}</td></tr>`;
  }).join("") : '<tr><td colspan="7" class="table-empty">No mod-combination observations yet. Sync supported tablet data or import a rare item and record its listing price.</td></tr>';
}
function div(value) { return value == null ? "—" : `${Number(value).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})} DIV`; }
function renderPaper() {
  const paper = state.paper;
  const empty = $("#paper-uninitialized");
  const workspace = $("#paper-workspace");
  const guardrails = portfolioGuardrailSummary(paper);
  const ring = $("#overview-capital-ring");
  if (ring) ring.style.background = `conic-gradient(var(--gold) 0 ${guardrails.deployedPctOfEquity}%, #353b30 ${guardrails.deployedPctOfEquity}% 100%)`;
  $("#overview-capital-value").textContent = guardrails.equity == null ? "—" : guardrails.equity.toFixed(2);
  $("#overview-capital-label").textContent = guardrails.initialized ? "DIV AT COST" : "PAPER WALLET";
  $("#overview-invested-limit").textContent = guardrails.initialized ? `${guardrails.deployed.toFixed(2)} / ${guardrails.maxInvested.toFixed(2)} DIV` : `Limit ${guardrails.maxInvested.toFixed(2)} DIV`;
  $("#overview-invested-bar").style.width = guardrails.deployedPctOfLimit + "%";
  $("#overview-reserve-value").textContent = guardrails.requiredReserve == null ? "Unavailable" : guardrails.initialized && guardrails.cash != null ? `${guardrails.cash.toFixed(2)} / ${guardrails.requiredReserve.toFixed(2)} DIV` : `${guardrails.requiredReserve.toFixed(2)} DIV target`;
  $("#overview-reserve-bar").style.width = (guardrails.reserveCoveragePct ?? 0) + "%";
  $("#overview-risk-note").textContent = !guardrails.initialized ? "Initialize the paper wallet to see live capital allocation. No real currency is moved." : guardrails.cash == null ? "Wallet value unavailable because one or more currency rates are missing or stale." : (paper.risk_warnings || []).join(" ") || "Risk limits apply to simulated purchases only. No trades are ever executed automatically.";
  if (!paper || !paper.initialized) {
    if (empty) empty.hidden = false;
    if (workspace) workspace.hidden = true;
    $("#overview-paper-balance").textContent = "—";
    $("#overview-paper-deployed").textContent = "—";
    $("#overview-paper-positions").textContent = "—";
    return;
  }
  if (empty) empty.hidden = true;
  if (workspace) workspace.hidden = false;
  const wallet = paper.wallet;
  $("#paper-divine").textContent = Number(wallet.divine_balance).toLocaleString();
  $("#paper-exalted").textContent = Number(wallet.exalted_balance).toLocaleString();
  $("#paper-chaos").textContent = Number(wallet.chaos_balance).toLocaleString();
  $("#paper-cash-div").textContent = div(paper.summary.cash_divine);
  $("#paper-deployed-div").textContent = div(paper.summary.deployed_divine);
  $("#paper-realized-pnl").textContent = div(paper.summary.realized_pnl_divine);
  $("#paper-unrealized-pnl").textContent = div(paper.summary.unrealized_pnl_divine);
  $("#overview-paper-balance").textContent = paper.summary.cash_divine == null ? "—" : Number(paper.summary.cash_divine).toFixed(2);
  $("#overview-paper-deployed").textContent = Number(paper.summary.deployed_divine ?? 0).toFixed(2);
  $("#overview-paper-positions").textContent = String((paper.positions || []).length);
  const fxEvidence = paper.fx_rate_evidence || {};
  const fxMeta = ["exalted", "chaos"].filter((key) => fxEvidence[key]).map((key) => {
    const evidence = fxEvidence[key];
    return `${titleCase(key)}: ${String(evidence.source)} · ${titleCase(evidence.price_kind)} · ${Number(evidence.age_hours).toFixed(1)}h`;
  }).join(" | ");
  $("#paper-rates").textContent = `Observed rates · 1 EX = ${paper.rates.exalted == null ? "unavailable" : Number(paper.rates.exalted).toFixed(5) + " DIV"} · 1 CHAOS = ${paper.rates.chaos == null ? "unavailable" : Number(paper.rates.chaos).toFixed(6) + " DIV"}${fxMeta ? " · " + fxMeta : ""}`;
  const risk = paper.risk_settings || {
    max_position_divine: 15,
    max_invested_divine: 75,
    reserve_mode: "amount",
    reserve_value: 25,
    max_loss_per_position_divine: 3,
    max_open_positions: 8,
  };
  $("#paper-risk-max-position").textContent = Number(risk.max_position_divine).toFixed(2) + " DIV";
  $("#paper-risk-max-invested").textContent = Number(risk.max_invested_divine).toFixed(2) + " DIV";
  $("#paper-risk-reserve").textContent = risk.reserve_mode === "percent"
    ? Number(risk.reserve_value).toFixed(1) + "%"
    : Number(risk.reserve_value).toFixed(2) + " DIV";
  $("#paper-risk-max-open").textContent = String(risk.max_open_positions);
  const warnings = paper.risk_warnings || [];
  $("#paper-risk-warning").textContent = "Loss warning: " + Number(risk.max_loss_per_position_divine).toFixed(2) + " DIV per position. Warnings never trigger an automatic sale. " + warnings.join(" ");
  const positions = paper.positions || [];
  $("#paper-position-count").textContent = `${positions.length} open position${positions.length === 1 ? "" : "s"} · max ${risk.max_open_positions}`;
  $("#paper-position-rows").innerHTML = positions.length ? positions.map((p) => {
    const pnl = p.unrealized_pnl_divine;
    const lossLimit = Number(risk.max_loss_per_position_divine || 0);
    const lossWarning = pnl != null && pnl < -lossLimit;
    const quoteMeta = p.market_price_source
      ? `<small class="table-subline">${escapeHtml(titleCase(p.market_price_kind))} · ${escapeHtml(p.market_price_quote_currency || "Unknown quote")} · ${escapeHtml(p.market_price_source)} · ${escapeHtml(p.market_price_league)} · ${escapeHtml(niceDate(p.market_price_observed_at))} · ${p.market_price_age_hours == null ? "Age unavailable" : Number(p.market_price_age_hours).toFixed(1) + "h old"}</small>`
      : '<small class="table-subline">No fresh quote in the active league</small>';
    return `<tr><td>${escapeHtml(p.item_name)}</td><td>${Number(p.quantity).toLocaleString()}</td><td>${div(p.average_cost_divine)}</td><td>${p.market_value_divine == null ? "—" : div(p.market_value_divine)}${quoteMeta}</td><td>${pnl == null ? "—" : `<span class="${lossWarning ? "type-pill estimate" : ""}" title="${lossWarning ? "Loss warning: below -" + lossLimit + " DIV. No automatic sale." : ""}">${div(pnl)}${lossWarning ? " · WARNING" : ""}</span>`}</td></tr>`;
  }).join("") : '<tr><td colspan="5" class="table-empty">No open paper positions.</td></tr>';
  const trades = paper.transactions || [];
  $("#paper-transaction-rows").innerHTML = trades.length ? trades.map((t) => {
    const fxMeta = t.fx_source && t.fx_source !== "legacy/unknown"
      ? `<small class="table-subline">FX: ${escapeHtml(t.fx_source)} · ${escapeHtml(titleCase(t.fx_price_kind))} · ${t.fx_observed_at ? escapeHtml(niceDate(t.fx_observed_at)) : "Identity rate"} · ${escapeHtml(t.fx_league || "League unavailable")}</small>`
      : '<small class="table-subline">Legacy transaction · FX provenance unavailable</small>';
    return `<tr><td>${escapeHtml(niceDate(t.created_at))}</td><td><span class="type-pill ${t.action === "buy" ? "listing" : "completed_trade"}">${escapeHtml(titleCase(t.action))}</span></td><td>${escapeHtml(t.item_name)}${fxMeta}</td><td>${Number(t.quantity).toLocaleString()}</td><td>${Number(t.total_divine).toFixed(2)} DIV</td><td>${t.realized_pnl_divine == null ? "—" : div(t.realized_pnl_divine)}</td></tr>`;
  }).join("") : '<tr><td colspan="6" class="table-empty">No transactions recorded yet.</td></tr>';
}
async function loadPaper() {
  try {
    const response = await fetch("/api/paper");
    if (!response.ok) throw new Error("Could not load paper portfolio.");
    state.paper = await response.json();
    renderPaper();
  } catch (error) {
    toast(error.message || "Could not load paper portfolio.");
  }
}
function renderResearchSuggestions() {
  const target = $("#research-suggestion-rows");
  if (!target) return;
  const suggestions = state.researchSuggestions || [];
  if (!suggestions.length) {
    target.innerHTML = '<p class="settings-help">No research gaps found in the active league. This only reflects stored observations.</p>';
    return;
  }
  target.innerHTML = suggestions.map((row, index) => `<article class="research-queue-row">
    <div class="research-queue-main"><strong>${escapeHtml(row.item_base)} · Tier ${row.tier}</strong><span>${escapeHtml(titleCase(row.item_family))} · ${escapeHtml(row.league)} · Priority ${row.priority} · ${escapeHtml(row.reason.replaceAll("_", " "))}</span><div class="preview-mods">${row.mods.map((mod) => `<span>${escapeHtml(mod)}</span>`).join("") || "<span>Base only</span>"}</div><small>${row.sample_count} samples (${row.priced_sample_count} Divine-normalized) · ${escapeHtml(row.latest_source)} · ${escapeHtml(titleCase(row.price_kind))} · ${row.age_hours}h old</small><small>${escapeHtml(row.notes)}</small></div>
    <div class="research-queue-actions"><button class="button button-secondary" type="button" data-research-suggestion-add="${index}">Add to queue</button></div>
  </article>`).join("");
}
async function loadResearchSuggestions() {
  const target = $("#research-suggestion-rows");
  if (!target) return;
  try {
    const response = await fetch("/api/research-queue/suggestions?max_age_hours=36&min_samples=3&limit=50");
    if (!response.ok) throw new Error("Could not load research suggestions.");
    state.researchSuggestions = await response.json();
    renderResearchSuggestions();
  } catch (error) {
    target.innerHTML = '<p class="settings-help">' + escapeHtml(error.message || "Research suggestions unavailable.") + '</p>';
  }
}
function renderResearchQueue() {
  const target = $("#research-queue-rows");
  if (!target) return;
  const tasks = state.researchQueue || [];
  $("#research-queue-count").textContent = tasks.length + " tasks";
  if (!tasks.length) { target.innerHTML = '<p class="settings-help">No research tasks yet. Use a suggestion or queue a Tablet / Waystone combination above.</p>'; return; }
  target.innerHTML = tasks.map((task) => `<article class="research-queue-row">
    <div class="research-queue-main"><strong>${escapeHtml(task.item_base)} · Tier ${task.tier}</strong><span>${escapeHtml(titleCase(task.item_family))} · ${escapeHtml(task.league)} · Priority ${task.priority} · ${escapeHtml(task.reason)}</span><div class="preview-mods">${task.mods.map((mod) => `<span>${escapeHtml(mod)}</span>`).join("") || "<span>Base only</span>"}</div><small>${escapeHtml(titleCase(task.status))} · Updated ${escapeHtml(niceDate(task.updated_at))}</small></div>
    <div class="research-queue-actions"><button class="button button-secondary" type="button" data-research-open="${task.id}">Open league search</button><button class="button button-secondary" type="button" data-research-copy="${task.id}">Copy details</button><select data-research-status="${task.id}"><option value="queued" ${task.status === "queued" ? "selected" : ""}>Queued</option><option value="ready_for_review" ${task.status === "ready_for_review" ? "selected" : ""}>Ready for review</option><option value="observed" ${task.status === "observed" ? "selected" : ""}>Observed</option><option value="stale" ${task.status === "stale" ? "selected" : ""}>Stale</option><option value="failed" ${task.status === "failed" ? "selected" : ""}>Failed</option></select><button class="button button-secondary" type="button" data-research-save="${task.id}">Update</button><button class="icon-button" type="button" data-research-delete="${task.id}" aria-label="Remove research task">×</button></div>
  </article>`).join("");
}
async function loadResearchQueue() {
  try {
    const response = await fetch("/api/research-queue");
    if (!response.ok) throw new Error("Could not load research queue.");
    state.researchQueue = await response.json();
    renderResearchQueue();
    await loadResearchSuggestions();
  } catch (error) { $("#research-queue-feedback").textContent = error.message || "Research queue unavailable."; }
}
function renderSettings() {
  if (!state.settings) return;
  const settings = state.settings;
  const presentation = experiencePresentation(settings);
  document.body.classList.toggle("experience-pro", presentation.mode === "pro");
  document.body.classList.toggle("experience-guided", presentation.mode === "guided");
  const leagueGuide = $("#league-start-guide");
  if (leagueGuide) leagueGuide.hidden = !presentation.leagueStartGuideEnabled;
  const guideLeague = $("#league-guide-league");
  if (guideLeague) guideLeague.textContent = String(settings.active_league || settings.league_selection || "CURRENT LEAGUE").toUpperCase();
  const leagueName = settings.active_league || settings.league_selection || "League unavailable";
  const modeName = titleCase(settings.game_mode || "softcore");
  const chip = $("#league-name");
  if (chip) chip.textContent = (leagueName + " · " + modeName).toUpperCase();
  for (const selector of ["#price-check-league", "#price-listing-league"]) {
    const field = $(selector);
    if (field) field.value = leagueName;
  }
  const form = $("#app-settings-form");
  if (form && document.activeElement?.form !== form) {
    form.elements.league_selection.value = settings.league_selection;
    form.elements.game_mode.value = settings.game_mode;
    form.elements.hotkey.value = settings.hotkey;
    form.elements.notifications_enabled.checked = Boolean(settings.notifications_enabled);
    form.elements.sound_enabled.checked = Boolean(settings.sound_enabled);
    form.elements.experience_mode.value = settings.experience_mode || "guided";
    form.elements.league_start_guide_enabled.checked = settings.league_start_guide_enabled !== false;
  }
  const risk = state.paper?.risk_settings;
  const riskForm = $("#paper-risk-form");
  if (risk && riskForm && document.activeElement?.form !== riskForm) {
    riskForm.elements.preset.value = risk.preset;
    riskForm.elements.reserve_mode.value = risk.reserve_mode;
    riskForm.elements.reserve_value.value = risk.reserve_value;
    riskForm.elements.max_position_divine.value = risk.max_position_divine;
    riskForm.elements.max_invested_divine.value = risk.max_invested_divine;
    riskForm.elements.max_loss_per_position_divine.value = risk.max_loss_per_position_divine;
    riskForm.elements.max_open_positions.value = risk.max_open_positions;
  }
  const exposureWarning = $("#paper-risk-exposure-warning");
  if (exposureWarning) exposureWarning.textContent = (state.paper?.risk_warnings || []).join(" ");
  const reserveHelp = $("#reserve-value-help");
  if (reserveHelp && risk) {
    reserveHelp.textContent = risk.reserve_mode === "percent"
      ? "This percentage of the total wallet value remains protected."
      : "This fixed Divine amount remains protected.";
  }
  const status = $("#hotkey-status");
  if (status) {
    const messages = {
      registered: "Hotkey registered: " + settings.hotkey,
      conflict: "Windows could not register " + settings.hotkey + ". It may be in use by another application; choose another shortcut.",
      restart_required: "Saved: " + settings.hotkey + ". Restart the application to activate the new hotkey.",
      unsupported: "The global hotkey is available in the packaged Windows app only.",
      not_started: "Configured: " + settings.hotkey + ". The packaged Windows app registers it on startup.",
    };
    status.textContent = messages[settings.hotkey_status] || "Hotkey status unavailable.";
  }
}
async function loadLeagueChoices() {
  const select = $("#settings-league");
  if (!select || select.dataset.loaded === "true") return;
  try {
    const response = await fetch("/api/sources/poe-ninja/leagues");
    if (!response.ok) return;
    const leagues = await response.json();
    for (const league of leagues) {
      if (!league.id || [...select.options].some((option) => option.value === league.id)) continue;
      select.add(new Option(league.name || league.id, league.id));
    }
    select.dataset.loaded = "true";
    if (state.settings) select.value = state.settings.league_selection;
  } catch {
    // Current and Standard remain available offline; a named league can be added later.
  }
}
function renderAlerts() {
  renderWatchlist();
  const rules = $("#alerts-rules");
  const events = $("#alerts-events");
  if (!rules || !events) return;
  rules.innerHTML = state.alerts.length ? state.alerts.map((alert) => `
    <article class="panel" style="padding:16px;margin-bottom:10px">
      <div class="panel-head"><div><h3>${escapeHtml(alert.item_query)}</h3><p>${escapeHtml(alert.league)} · ${escapeHtml(titleCase(alert.price_kind))} · max data age ${alert.max_age_hours}h</p></div><strong>${Number(alert.target_divine).toFixed(2)} DIV</strong></div>
      <p class="settings-help">${[alert.item_base, alert.item_family, alert.tier == null ? "" : "Tier " + alert.tier].filter(Boolean).map(escapeHtml).join(" · ") || "Any base / family / tier"}${alert.mods?.length ? " · Mods: " + alert.mods.map(escapeHtml).join(" + ") + " (" + escapeHtml(alert.mods_match) + ")" : " · Any modifiers"}</p>
      <p class="settings-help">${alert.enabled ? (alert.armed ? "Active · waiting for a qualifying observation" : "Triggered · waiting for price to rise above target before re-arming") : "Paused"}${alert.expires_at ? " · Expires " + escapeHtml(niceDate(alert.expires_at)) : ""}</p>
      ${alert.last_observed ? `<p class="settings-help">Last seen: ${escapeHtml(alert.last_observed.item_name)} · ${alert.last_observed.price_divine == null ? `${Number(alert.last_observed.price_amount).toLocaleString()} ${escapeHtml(alert.last_observed.price_currency)} (not normalized)` : `${Number(alert.last_observed.price_divine).toFixed(2)} DIV`} · ${escapeHtml(titleCase(alert.last_observed.price_kind))} · ${escapeHtml(alert.last_observed.source)} · ${escapeHtml(niceDate(alert.last_observed.observed_at))} · <strong>${escapeHtml(titleCase(alert.last_observed.freshness))}</strong></p>` : '<p class="settings-help">Last seen: No matching listing or completed-trade observation stored.</p>'}
      <div class="preview-actions"><button class="button button-secondary" type="button" data-alert-toggle="${alert.id}" data-enabled="${alert.enabled ? "true" : "false"}">${alert.enabled ? "Pause" : "Resume"}</button><button class="button button-secondary" type="button" data-alert-delete="${alert.id}">Delete</button></div>
    </article>`).join("") : '<div class="empty-state"><strong>No price alerts yet</strong><p>Create a rule to watch a name in your selected league.</p></div>';
  events.innerHTML = state.alertEvents.length ? state.alertEvents.map((entry) => `
    <article class="panel" data-alert-event="${entry.id}" style="padding:14px;margin-bottom:8px">
      <div class="panel-head"><div><h3>${escapeHtml(entry.item_name)}</h3><p>${escapeHtml(entry.league)} · ${escapeHtml(titleCase(entry.price_kind))} · ${escapeHtml(entry.source)}</p></div><strong>${escapeHtml(alertPriceLabel(entry))}</strong></div>
      <p class="settings-help">Target ${Number(entry.target_divine).toFixed(2)} DIV · observed ${escapeHtml(niceDate(entry.observed_at))} · ${entry.read ? "Read" : "New"}</p>
      ${entry.read ? "" : `<button class="button button-secondary" type="button" data-alert-read="${entry.id}">Mark as read</button>`}
    </article>`).join("") : '<div class="empty-state"><strong>No alert hits recorded</strong><p>Matches will appear here when a fresh eligible observation reaches your target.</p></div>';
  const league = $("#alert-league");
  if (league && state.settings && document.activeElement?.form !== $("#price-alert-form")) league.value = state.settings.active_league || state.settings.league_selection;
  const watchLeague = $("#watchlist-league");
  if (watchLeague && state.settings && document.activeElement?.form !== $("#watchlist-form")) watchLeague.value = state.settings.active_league || state.settings.league_selection;
  $("#alerts-unread-count").textContent = String(state.alertUnreadCount);
}
function renderWatchlist() {
  const container = $("#watchlist-entries");
  if (!container) return;
  const entries = state.alerts || [];
  if (!entries.length) { container.innerHTML = '<div class="empty-state"><strong>Your watchlist is empty</strong><p>Add an item or currency above. Existing market history appears when a matching observation is available.</p></div>'; return; }
  container.innerHTML = entries.map((entry) => {
    const kind = entry.watch_type === "currency" ? "Currency" : "Item";
    const last = entry.last_observed;
    const nativePrice = last ? Number(last.price_amount).toLocaleString(undefined, {maximumFractionDigits: 4}) + " " + escapeHtml(last.price_currency) : "";
    const price = !last ? "No observation yet" : (last.price_divine == null ? nativePrice + " · not normalized" : (last.price_currency.toLowerCase().includes("divine") ? nativePrice : nativePrice + " (≈ " + Number(last.price_divine).toFixed(3) + " DIV)"));
    const freshness = last ? titleCase(last.freshness) : "Unavailable";
    const source = last ? " · " + escapeHtml(last.source) + " · " + escapeHtml(niceDate(last.observed_at)) : "";
    const status = !entry.enabled ? "Paused" : (entry.armed ? "Active · waiting for target" : "Triggered · re-arms after price rises above target");
    const medianRule = entry.min_discount_pct == null ? "" : " · additionally ≥" + Number(entry.min_discount_pct).toFixed(1) + "% below the 7-day median (3+ comparable samples)";
    return '<article class="panel" style="padding:14px;margin-bottom:8px"><div class="panel-head"><div><span class="optional-label">' + kind.toUpperCase() + '</span><h3>' + escapeHtml(entry.item_query) + '</h3><p>' + escapeHtml(entry.league) + ' · ' + escapeHtml(titleCase(entry.price_kind)) + '</p></div><strong>' + Number(entry.target_divine).toFixed(3) + ' DIV</strong></div><p class="settings-help">Last price: <b>' + price + '</b> · ' + freshness + source + '</p><p class="settings-help">' + status + ' · max age ' + entry.max_age_hours + 'h' + medianRule + '</p><div class="preview-actions"><button class="button button-secondary" type="button" data-alert-toggle="' + entry.id + '" data-enabled="' + (entry.enabled ? "true" : "false") + '">' + (entry.enabled ? "Pause" : "Resume") + '</button><button class="button button-secondary" type="button" data-alert-delete="' + entry.id + '">Remove</button></div></article>';
  }).join("");
}
let alertAudioContext = null;
function getAlertAudioContext() {
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return null;
  if (!alertAudioContext || alertAudioContext.state === "closed") alertAudioContext = new AudioContextClass();
  return alertAudioContext;
}
function primeAlertAudio() {
  try {
    const context = getAlertAudioContext();
    if (!context || context.state !== "suspended") return;
    context.resume().catch(() => {});
  } catch { /* WebView2 may not expose or allow Web Audio. */ }
}
document.addEventListener("pointerdown", primeAlertAudio, { once: true, passive: true });
document.addEventListener("keydown", primeAlertAudio, { once: true });
function playAlertSound() {
  try {
    const context = getAlertAudioContext();
    if (!context) return false;
    const playTone = () => {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.frequency.value = 880;
      gain.gain.value = 0.045;
      oscillator.connect(gain); gain.connect(context.destination);
      oscillator.onended = () => { oscillator.disconnect(); gain.disconnect(); };
      oscillator.start();
      oscillator.stop(context.currentTime + 0.16);
    };
    if (context.state === "suspended") context.resume().then(playTone).catch(() => {});
    else playTone();
    return true;
  } catch { return false; }
}
function notifyAlertHit(entry) {
  const price = alertPriceLabel(entry);
  toast(`Price alert: ${entry.item_name} at ${price}.`);
  if (state.settings?.notifications_enabled && "Notification" in window && Notification.permission === "granted") {
    try {
      const notification = new Notification("PoE 2 Market Terminal · Price alert", { body: `${entry.item_name} · ${price} · ${entry.league}` });
      notification.onclick = () => {
        window.focus();
        setView("alerts");
        window.requestAnimationFrame(() => document.querySelector(`[data-alert-event="${entry.id}"]`)?.scrollIntoView({block:"center"}));
        notification.close();
      };
    } catch { /* Host may block desktop notifications. */ }
  }
  if (state.settings?.sound_enabled) playAlertSound();
}
async function reloadAlerts() {
  const [rulesResponse, eventsResponse, unreadCountResponse] = await Promise.all([
    fetch("/api/alerts"),
    fetch("/api/alerts/events?limit=100"),
    fetch("/api/alerts/events/unread-count"),
  ]);
  if (!rulesResponse.ok || !eventsResponse.ok || !unreadCountResponse.ok) {
    throw new Error("Could not load price alerts.");
  }
  const rules = await rulesResponse.json();
  const events = await eventsResponse.json();
  const unreadCount = await unreadCountResponse.json();
  const previousIds = new Set(state.alertEvents.map((entry) => entry.id));
  const firstLoad = !state.alertEventsLoaded;
  state.alerts = rules;
  state.alertEvents = events;
  state.alertUnreadCount = Number(unreadCount.unread_count || 0);
  state.alertEventsLoaded = true;
  if (!firstLoad) {
    for (const entry of events) if (!previousIds.has(entry.id)) notifyAlertHit(entry);
  }
  renderAlerts();
}
function renderCurrencyPulse() {
  const container = $("#currency-pulse-rows");
  const status = $("#currency-pulse-status");
  if (!container || !status) return;
  const rows = state.currencyPulse || [];
  const actionable = rows.filter((row) => row.signal !== "neutral");
  status.textContent = rows.length ? rows.length + " MARKET ASSETS TRACKED" : "WAITING FOR HISTORY";
  if (!actionable.length) {
    container.innerHTML = '<div class="empty-state"><strong>No actionable exchange-market trend yet</strong><p>Signals need at least four fresh snapshots. Keep the supported exchange feeds running; no trade-site polling is used.</p></div>';
    return;
  }
  const labels = {
    buy_watch: "BUY WATCH",
    sell_watch: "SELL WATCH",
    wait_for_stabilization: "WAIT · FALLING",
    rally_watch: "RALLY · HOLD",
    momentum_up: "MOMENTUM UP",
    momentum_down: "MOMENTUM DOWN",
  };
  container.innerHTML = actionable.slice(0, 8).map((row) => {
    const deviation = Number(row.deviation_pct);
    const momentum = row.momentum_pct == null ? "—" : (Number(row.momentum_pct) > 0 ? "+" : "") + Number(row.momentum_pct).toFixed(1) + "%";
    const freshness = Number(row.age_hours) < 2 ? "FRESH" : Number(row.age_hours) < 12 ? "AGING" : "STALE";
    return `<article class="currency-pulse-card pulse-${escapeHtml(row.signal)}">
      <div class="currency-pulse-top"><strong>${escapeHtml(row.item_name)}</strong><span>${escapeHtml(labels[row.signal] || "WATCH")}</span></div>
      <div class="currency-pulse-meta">${escapeHtml(titleCase(row.exchange_type || "Currency"))}</div>
      <div class="currency-pulse-price">${Number(row.price).toLocaleString(undefined,{maximumFractionDigits:3})} ${escapeHtml(row.quote_currency)}</div>
      <div class="currency-pulse-stats"><span>vs median <b>${deviation > 0 ? "+" : ""}${deviation.toFixed(1)}%</b></span><span>momentum <b>${momentum}</b></span></div>
      <div class="currency-pulse-meta">${escapeHtml(row.confidence)} confidence · ${row.sample_count} snapshots · ${freshness} · ${escapeHtml(niceDate(row.observed_at))}</div>
      <div class="currency-pulse-meta">Reported volume: ${row.volume_primary_value == null ? "unavailable" : Number(row.volume_primary_value).toLocaleString(undefined,{maximumFractionDigits:2}) + " " + escapeHtml(row.quote_currency)}</div>
    </article>`;
  }).join("");
}
function renderExchangeMatrix() {
  const container = $("#currency-exchange-rows");
  const status = $("#currency-exchange-status");
  if (!container || !status) return;
  const matrix = state.exchangeMatrix || {};
  const pairs = matrix.pairs || [];
  status.textContent = pairs.length ? pairs.length + " CROSS-RATES" : "WAITING FOR DATA";
  if (!pairs.length) {
    container.innerHTML = '<div class="empty-state"><strong>Exchange matrix is waiting for comparable quotes</strong><p>Sync the supported currency feed. At least two currencies must have fresh listing quotes in the same league, source and quote currency.</p></div>';
    return;
  }
  container.innerHTML = `<div class="currency-exchange-table-wrap"><table class="currency-exchange-table">
    <thead><tr><th>FROM</th><th>TO</th><th>INDICATIVE RATE</th><th>QUOTE BASIS</th><th>REPORTED VOLUME</th><th>CONFIDENCE</th></tr></thead>
    <tbody>${pairs.slice(0, 16).map((pair) => `<tr>
      <td>${escapeHtml(pair.from_currency)}<small>${escapeHtml(titleCase(pair.from_exchange_type || "Currency"))}</small></td>
      <td>${escapeHtml(pair.to_currency)}<small>${escapeHtml(titleCase(pair.to_exchange_type || "Currency"))}</small></td>
      <td><strong>${Number(pair.rate).toLocaleString(undefined,{maximumFractionDigits:5})}</strong> <span>per 1</span></td>
      <td>${escapeHtml(pair.quote_currency)}</td>
      <td><small>From: ${pair.from_volume_primary_value == null ? "—" : Number(pair.from_volume_primary_value).toLocaleString(undefined,{maximumFractionDigits:2})}</small><small>To: ${pair.to_volume_primary_value == null ? "—" : Number(pair.to_volume_primary_value).toLocaleString(undefined,{maximumFractionDigits:2})}</small></td>
      <td><span class="exchange-confidence confidence-${escapeHtml(pair.confidence)}">${escapeHtml(pair.confidence)}</span><small>${pair.sample_count} snapshots</small><small>${escapeHtml(niceDate(pair.observed_at))}</small></td>
    </tr>`).join("")}</tbody>
  </table></div>`;
}
function renderMarketRegime() {
  const regime = state.marketRegime || {};
  const assets = regime.assets || [];
  const categories = regime.categories || [];
  const labels = {broad_uptrend: 'Broad upward movement', broad_downtrend: 'Broad downward movement', mixed: 'Mixed / sideways market', insufficient: 'Not enough reliable history'};
  const headline = $('#regime-headline');
  if (!headline) return;
  headline.textContent = labels[regime.status] || 'Waiting for enough history';
  $('#regime-subtitle').textContent = regime.league ? `${regime.league} · ${regime.minimum_samples || 4}+ snapshots per asset · last ${regime.max_age_hours || 36} hours` : 'Active league unavailable.';
  $('#regime-coverage').textContent = regime.tracked_assets ? `${regime.tracked_assets} SERIES · STORED DATA` : 'NO COVERAGE';
  $('#regime-assets').textContent = String(regime.tracked_assets || 0);
  $('#regime-up').textContent = String(regime.up || 0);
  $('#regime-down').textContent = String(regime.down || 0);
  $('#regime-breadth').textContent = regime.breadth_pct == null ? '—' : `${regime.breadth_pct > 0 ? '+' : ''}${Number(regime.breadth_pct).toFixed(0)}%`;
  const total = Number(regime.tracked_assets || 0) || 1;
  $('#regime-up-bar').style.width = `${Number(regime.up || 0) / total * 100}%`;
  $('#regime-flat-bar').style.width = `${Number(regime.flat || 0) / total * 100}%`;
  $('#regime-down-bar').style.width = `${Number(regime.down || 0) / total * 100}%`;
  $('#regime-interpretation').textContent = regime.status === 'broad_uptrend' ? 'More tracked assets are moving up than down. Check individual prices and liquidity before acting.' : regime.status === 'broad_downtrend' ? 'Downward movement is broad across the tracked sample. Avoid treating isolated rebounds as a market turn.' : regime.status === 'mixed' ? 'The tracked market is mixed. Look at category-level movement rather than assuming one economy-wide direction.' : 'Not enough comparable history is available yet. Keep collecting snapshots; no market direction is inferred.';
  $('#regime-category-grid').innerHTML = categories.length ? categories.map((row) => {
    const sign = Number(row.median_change_pct) > 0 ? '+' : '';
    const volatility = row.median_volatility_pct == null ? '—' : `${Number(row.median_volatility_pct).toFixed(1)}%`;
    return `<article class="regime-category-card"><div class="regime-category-top"><strong>${escapeHtml(titleCase(row.category))}</strong><span class="regime-status-${escapeHtml(row.status)}">${escapeHtml(titleCase(row.status))}</span></div><div class="regime-category-change">${sign}${Number(row.median_change_pct).toFixed(1)}%</div><div class="regime-category-meta">Median change vs own baseline</div><div class="regime-category-counts"><span>↑ <b>${row.up}</b></span><span>→ <b>${row.flat}</b></span><span>↓ <b>${row.down}</b></span><span><b>${row.tracked_assets}</b> assets</span></div><div class="regime-category-meta">Volatility ${volatility} · oldest data ${Number(row.max_age_hours).toFixed(1)}h</div></article>`;
  }).join('') : '<div class="panel empty-state"><strong>Building category coverage</strong><p>Each asset needs at least four recent comparable listing snapshots.</p></div>';
  $('#regime-asset-count').textContent = `${assets.length} ASSETS`;
  $('#regime-asset-rows').innerHTML = assets.length ? assets.slice(0, 20).map((row) => {
    const change = Number(row.change_pct);
    return `<tr><td>${escapeHtml(row.item_name)}</td><td>${escapeHtml(titleCase(row.category))}</td><td><span class="regime-change-${escapeHtml(row.direction)}">${change > 0 ? '+' : ''}${change.toFixed(1)}%</span></td><td>${row.volatility_pct == null ? '—' : Number(row.volatility_pct).toFixed(1) + '%'}</td><td>${row.sample_count}</td><td>${escapeHtml(row.quote_currency)}</td><td>${Number(row.age_hours).toFixed(1)}h</td></tr>`;
  }).join('') : '<tr><td colspan="7" class="table-empty">No qualifying assets. More stored snapshots are needed.</td></tr>';
}
function renderData() {
  $("#stat-observations").textContent = Number(state.health?.observations ?? state.observations.length).toLocaleString();
  $("#sidebar-version").textContent = state.health?.version || "—";
  $("#settings-version").textContent = state.health?.version || "—";
  $("#settings-observations").textContent = String(state.health?.observations ?? state.observations.length);
  $("#settings-status").textContent = state.health?.status === "ok" ? "Connected" : "Unavailable";
  $("#connection-label").textContent = state.health?.status === "ok" ? "Engine connected" : "Local terminal";
  $("#connection-detail").textContent = state.health?.status === "ok" ? "API responding normally" : "Waiting for backend";
  $("#recent-observations").innerHTML = state.observations.length ? state.observations.slice(0,5).map(renderObservationRow).join("") : '<div class="empty-state"><div class="empty-glyph">⌕</div><strong>Your market feed is waiting</strong><p>Sync a supported source to collect real listing observations.</p><button class="button button-secondary" data-open-view="sources">Configure data sources</button></div>';
  renderMarket(); renderMods(); renderPaper(); renderScanner(); renderOpportunityCockpit(); renderCurrencyPulse(); renderExchangeMatrix(); renderMarketRegime(); renderSettings();
  if (state.profile) {
    $("#stash-divine").textContent = Number(state.profile.divine_orbs).toLocaleString();
    $("#stash-exalted").textContent = Number(state.profile.exalted_orbs).toLocaleString();
    $("#stash-chaos").textContent = Number(state.profile.chaos_orbs).toLocaleString();
    const settingsForm = $("#profile-form");
    if (settingsForm && document.activeElement?.form !== settingsForm) {
      settingsForm.elements.divine_orbs.value = state.profile.divine_orbs;
      settingsForm.elements.exalted_orbs.value = state.profile.exalted_orbs;
      settingsForm.elements.chaos_orbs.value = state.profile.chaos_orbs;
    }
  }
}
async function refreshData() {
  const button = $("#refresh-button"); button?.classList.add("spinning");
  try {
    const [healthResponse, marketResponse, modsResponse, profileResponse, paperResponse, settingsResponse, pulseResponse, exchangeResponse, regimeResponse, scenarioResponse] = await Promise.all([fetch("/api/health"), fetch("/api/market/observations?limit=500"), fetch("/api/mods/valuations?limit=10000"), fetch("/api/profile"), fetch("/api/paper"), fetch("/api/settings"), fetch("/api/market/currency-pulse"), fetch("/api/market/exchange-matrix"), fetch("/api/market/regime"), fetch("/api/market/price-scenarios")]);
    if (!healthResponse.ok || !marketResponse.ok || !modsResponse.ok || !profileResponse.ok || !paperResponse.ok || !settingsResponse.ok || !pulseResponse.ok || !exchangeResponse.ok || !regimeResponse.ok || !scenarioResponse.ok) throw new Error("The local API returned an error.");
    state.health = await healthResponse.json(); state.observations = await marketResponse.json(); state.modValuations = await modsResponse.json(); state.profile = await profileResponse.json(); state.paper = await paperResponse.json(); state.settings = await settingsResponse.json(); state.currencyPulse = (await pulseResponse.json()).signals || []; state.exchangeMatrix = await exchangeResponse.json(); state.marketRegime = await regimeResponse.json(); state.priceScenarios = await scenarioResponse.json();
    await loadScanner();
    renderData();
    await reloadAlerts();
    await loadResearchQueue();
    await loadLeagueChoices();
    if (!state.profile.configured) $("#first-run-overlay").hidden = false;
  } catch (error) {
    $("#connection-detail").textContent = "Could not reach local API";
    toast("Could not refresh local market data.");
  } finally { button?.classList.remove("spinning"); }
  await loadWorkerStatus();
}
async function loadRetentionPreview() {
  const feedback = $("#retention-feedback");
  const list = $("#retention-tables");
  if (!feedback || !list) return;
  const age = Number($("#retention-age")?.value || 90);
  feedback.textContent = "Refreshing read-only retention inventory…";
  try {
    const response = await fetch("/api/data/retention?older_than_days=" + encodeURIComponent(age));
    const report = await readJsonResponse(response, "Retention preview");
    if (!response.ok) throw new Error(report.detail || "Retention preview unavailable.");
    const entries = Object.entries(report.tables || {});
    list.innerHTML = entries.map(([name, row]) => {
      const candidate = Boolean(row.retention_candidate);
      return '<div class="setting-row retention-row"><span><strong>' + escapeHtml(titleCase(name.replaceAll("_", " "))) + '</strong><small>' +
        Number(row.rows || 0).toLocaleString() + ' rows · oldest ' + escapeHtml(row.oldest ? niceDate(row.oldest) : "—") +
        '</small></span><b>' + (candidate ? Number(row.older_than_cutoff || 0).toLocaleString() + ' candidates' : 'Protected') + '</b></div>';
    }).join("");
    feedback.textContent = 'Read-only preview · ' + Number(report.total_rows || 0).toLocaleString() +
      ' rows across ' + entries.length + ' tables · cutoff ' + niceDate(report.cutoff) +
      ' · no deletion performed.';
  } catch (error) {
    feedback.textContent = String(error.message || "Retention preview unavailable.");
    list.innerHTML = "";
  }
}
$("#retention-refresh")?.addEventListener("click", loadRetentionPreview);
$("#retention-age")?.addEventListener("change", loadRetentionPreview);

function renderSyncDiagnostics(worker) {
  const panel = $("#sync-diagnostics");
  if (!panel) return;
  const result = worker.last_result;
  const state = $("#sync-diagnostics-state");
  const summary = $("#sync-diagnostics-summary");
  const categories = $("#sync-diagnostics-categories");
  const errors = $("#sync-diagnostics-errors");
  if (!result) {
    if (state) state.textContent = worker.last_error ? "No completed snapshot" : "Waiting for first sync";
    if (summary) summary.replaceChildren();
    if (categories) categories.textContent = "No category results are available yet.";
    if (errors) errors.textContent = worker.last_error || "A successful or partial snapshot will populate this panel.";
    return;
  }
  const categoryCounts = result.categories || {};
  const categoryErrors = result.category_errors || {};
  const categoryNames = [...new Set([...Object.keys(categoryCounts), ...Object.keys(categoryErrors)])].sort();
  const totalRows = Number(result.market_observations_added || 0) + Number(result.market_observations_duplicate || 0);
  const totalMods = Number(result.mod_combinations_added || 0) + Number(result.mod_combinations_duplicate || 0);
  const lastSync = worker.last_success_at ? niceDate(worker.last_success_at) : "unknown";
  if (state) state.textContent = result.partial ? "PARTIAL · " + Object.keys(categoryErrors).length + " category failure(s)" : "COMPLETE · all collected categories succeeded";
  if (summary) {
    const metrics = [
      ["Last snapshot", lastSync],
      ["League", result.league || "unknown"],
      ["Market rows", `${Number(result.market_observations_added || 0)} new · ${Number(result.market_observations_duplicate || 0)} duplicates · ${totalRows} seen`],
      ["Mod combinations", `${Number(result.mod_combinations_added || 0)} new · ${Number(result.mod_combinations_duplicate || 0)} duplicates · ${totalMods} seen`],
      ["Research queue", String(result.research_queue_updates ?? 0)],
    ];
    summary.replaceChildren(...metrics.map(([label, value]) => {
      const item = document.createElement("div");
      const heading = document.createElement("span");
      const detail = document.createElement("strong");
      heading.textContent = label;
      detail.textContent = value;
      item.append(heading, detail);
      return item;
    }));
  }
  if (categories) {
    categories.replaceChildren(...categoryNames.map((name) => {
      const row = document.createElement("div");
      row.className = "sync-category-row";
      const label = document.createElement("strong");
      const count = document.createElement("span");
      const issue = categoryErrors[name];
      label.textContent = name;
      count.textContent = issue ? "FAILED" : `${Number(categoryCounts[name] || 0)} observations`;
      if (issue) row.classList.add("sync-category-failed");
      row.append(label, count);
      return row;
    }));
    if (!categoryNames.length) categories.textContent = "The provider returned no per-category counts.";
  }
  if (errors) {
    errors.textContent = categoryNames.filter((name) => categoryErrors[name])
      .map((name) => `${name}: ${categoryErrors[name]}`).join(" · ") ||
      (result.partial ? "Partial sync reported without category details." : "No category failures reported.");
  }
}
async function loadWorkerStatus() {
  const status = $("#poe-ninja-sync-status");
  if (!status) return;
  try {
    const response = await fetch("/api/worker/status");
    if (!response.ok) throw new Error("Worker status unavailable");
    const worker = await readJsonResponse(response, "Worker status");
    const next = worker.next_run_at ? niceDate(worker.next_run_at) : "not scheduled";
    const last = worker.last_success_at ? niceDate(worker.last_success_at) : "not yet";
    const categoryErrors = worker.last_result?.category_errors || {};
    const state = workerStatusLabel(worker);
    status.textContent = `BACKGROUND WORKER · ${state} · LAST ${last} · NEXT ${next}`;
    const categoryDetails = Object.entries(categoryErrors).map(([category, error]) => `${category}: ${error}`);
    status.title = [worker.last_error, ...categoryDetails, worker.scope].filter(Boolean).join("\n");
    renderSyncDiagnostics(worker);
  } catch (error) {
    status.textContent = "BACKGROUND WORKER STATUS UNAVAILABLE";
    status.title = String(error?.message || "Worker status unavailable");
  }
}
async function syncPoeNinja(showToast = true) {
  const button = $("#poe-ninja-sync");
  const status = $("#poe-ninja-sync-status");
  if (button) button.disabled = true;
  if (status) status.textContent = "SYNCING LIVE ECONOMY DATA…";
  try {
    const response = await fetch("/api/sources/poe-ninja/sync", { method: "POST" });
    const result = await readJsonResponse(response, "poe.ninja sync");
    if (!response.ok) throw new Error(result.detail || "poe.ninja sync failed");
    state.lastSync = new Date().toISOString();
    const summary = syncResultSummary(result);
    if (status) {
      status.textContent = summary.status;
      status.title = summary.details.join("\n");
    }
    await refreshData();
    await loadWorkerStatus();
    if (showToast) toast(summary.message);
  } catch (error) {
    if (status) status.textContent = `SYNC FAILED · ${String(error.message || "Unknown error").slice(0, 110)}`;
    if (showToast) toast(String(error.message || "Market sync failed."));
  } finally { if (button) button.disabled = false; }
}
function openScannerCandidateReview(row) {
  if (!row || row.price_kind !== "listing") return;
  if (!Number.isFinite(Number(row.current_price_amount)) || Number(row.current_price_amount) <= 0 ||
      !String(row.item_base || "").trim() || !String(row.league || "").trim()) {
    toast("This scanner signal lacks the exact raw price or item identity required for a safe review.");
    return;
  }
  const form = $("#price-listing-form");
  form.elements.item_name.value = row.item_name || "";
  form.elements.item_base.value = row.item_base || "";
  form.elements.item_family.value = ["equipment", "tablet", "waystone"].includes(row.item_family) ? row.item_family : "equipment";
  form.elements.tier.value = row.tier == null ? "" : String(row.tier);
  form.elements.league.value = row.league;
  form.elements.price_amount.value = String(row.current_price_amount);
  form.elements.price_currency.value = row.price_currency;
  form.elements.mods.value = (row.mods || []).join("\n");
  form.dataset.item_family = form.elements.item_family.value;
  form.dataset.tier = row.tier == null ? "" : String(row.tier);
  form.dataset.mods = JSON.stringify(row.mods || []);
  for (const name of ["sale_price", "fee_pct", "fixed_fee_sale_currency"]) form.elements[name].value = "";
  form.elements.additional_cost_divine.value = "0";
  $("#price-listing-feedback").textContent = "Scanner candidate loaded. Review the exact stored asking price and market evidence below.";
  setView("price-check");
  $("#price-sniper-evaluate").click();
}

document.addEventListener("click", async (event) => {
  const refreshSuggestions = event.target.closest("#research-suggestions-refresh");
  if (refreshSuggestions) { await loadResearchSuggestions(); return; }
  const addSuggestion = event.target.closest("[data-research-suggestion-add]");
  if (addSuggestion) {
    const suggestion = state.researchSuggestions[Number(addSuggestion.dataset.researchSuggestionAdd)];
    if (!suggestion) return;
    try {
      const payload = {item_family:suggestion.item_family,item_base:suggestion.item_base,tier:suggestion.tier,mods:suggestion.mods,league:suggestion.league,priority:suggestion.priority,reason:suggestion.reason,notes:suggestion.notes};
      const response = await fetch("/api/research-queue", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not add suggestion.");
      $("#research-queue-feedback").textContent = "Added " + result.item_base + " · Tier " + result.tier + " to the review queue.";
      await loadResearchQueue();
    } catch (error) { $("#research-queue-feedback").textContent = String(error.message || "Could not add suggestion."); }
    return;
  }
  const queueButton = event.target.closest(".queue-combo-button");
  if (queueButton) {
    try {
      const payload = JSON.parse(queueButton.dataset.queuePayload);
      const response = await fetch("/api/research-queue", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not queue combination.");
      $("#research-queue-feedback").textContent = "Queued " + result.item_base + " · Tier " + result.tier + ". Official trade searches remain manual.";
      await loadResearchQueue();
    } catch (error) { $("#research-queue-feedback").textContent = String(error.message || "Could not queue combination."); }
    return;
  }
  const openResearch = event.target.closest("[data-research-open]");
  if (openResearch) {
    const task = state.researchQueue.find((entry) => entry.id === Number(openResearch.dataset.researchOpen));
    if (task) {
      window.open("https://www.pathofexile.com/trade2/search/" + encodeURIComponent(task.league), "_blank", "noopener");
      $("#research-queue-feedback").textContent = "Opened the league search. Enter the queued base, tier and modifiers manually; no background trade query was sent.";
    }
    return;
  }
  const copyResearch = event.target.closest("[data-research-copy]");
  if (copyResearch) {
    const task = state.researchQueue.find((entry) => entry.id === Number(copyResearch.dataset.researchCopy));
    if (task) {
      const text = [task.item_family, task.item_base, "Tier " + task.tier, task.league, ...task.mods].join("\\n");
      try { await navigator.clipboard.writeText(text); $("#research-queue-feedback").textContent = "Search details copied."; }
      catch { $("#research-queue-feedback").textContent = "Clipboard unavailable. Select the visible task details manually."; }
    }
    return;
  }
  const saveResearch = event.target.closest("[data-research-save]");
  if (saveResearch) {
    const id = Number(saveResearch.dataset.researchSave);
    const status = $(`[data-research-status="${id}"]`).value;
    try {
      const response = await fetch("/api/research-queue/" + id, {method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({status})});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not update task.");
      $("#research-queue-feedback").textContent = "Research task updated.";
      await loadResearchQueue();
    } catch (error) { $("#research-queue-feedback").textContent = String(error.message || "Could not update task."); }
    return;
  }
  const deleteResearch = event.target.closest("[data-research-delete]");
  if (deleteResearch) {
    const id = Number(deleteResearch.dataset.researchDelete);
    try {
      const response = await fetch("/api/research-queue/" + id, {method:"DELETE"});
      if (!response.ok) throw new Error("Could not remove research task.");
      $("#research-queue-feedback").textContent = "Research task removed.";
      await loadResearchQueue();
    } catch (error) { $("#research-queue-feedback").textContent = String(error.message || "Could not remove task."); }
    return;
  }  const scannerReview = event.target.closest("[data-scanner-review]");
  if (scannerReview) {
    openScannerCandidateReview(state.scanner[Number(scannerReview.dataset.scannerReview)]);
    return;
  }
  const opportunityReview = event.target.closest("[data-opportunity-review]");
  if (opportunityReview) {
    openScannerCandidateReview(state.scanner[Number(opportunityReview.dataset.opportunityReview)]);
    return;
  }
  const previewRow = event.target.closest("#market-rows tr[data-preview-index]");
  if (previewRow) { renderItemPreview(Number(previewRow.dataset.previewIndex)); return; }
  if (event.target.closest("#market-preview-compare")) { addSelectedToCompare(); return; }
  if (event.target.closest("#market-preview-close")) { $("#market-item-preview").hidden = true; return; }
  if (event.target.closest("#market-compare-clear")) { state.comparison = []; renderCompare(); return; }
  const removeCompare = event.target.closest("[data-remove-compare]");
  if (removeCompare) { state.comparison.splice(Number(removeCompare.dataset.removeCompare), 1); renderCompare(); return; }
  const nav = event.target.closest("[data-view]"); if (nav) { setView(nav.dataset.view); if (["scanner", "opportunities"].includes(nav.dataset.view)) await loadOpportunityCockpit(); }
  const open = event.target.closest("[data-open-view]"); if (open) setView(open.dataset.openView);
  const category = event.target.closest("[data-category]"); if (category) { $("#category-filter").value = category.dataset.category; setView("market"); renderMarket(); }
  if (event.target.closest("#poe-ninja-sync")) await syncPoeNinja();
  if (event.target.closest("#scanner-refresh")) await loadScanner();
  if (event.target.closest("#opportunity-refresh")) await loadOpportunityCockpit();
  const opportunityMarket = event.target.closest("[data-opportunity-market]");
  if (opportunityMarket) {
    $("#market-search").value = opportunityMarket.dataset.opportunityMarket || "";
    $("#category-filter").value = "";
    $("#kind-filter").value = "";
    setView("market");
    renderMarket();
    return;
  }
  if (event.target.closest("[data-opportunity-price-check]")) {
    setView("price-check");
    $("#price-check-item-text")?.focus();
    $("#price-check-feedback").textContent = "Paste the copied in-game item text here. Market candidates are not a substitute for the actual item clipboard.";
    return;
  }
  if (event.target.closest("#parse-item-button")) await parsePastedItem();
  const alertToggle = event.target.closest("[data-alert-toggle]");
  if (alertToggle) {
    try {
      const response = await fetch("/api/alerts/" + alertToggle.dataset.alertToggle, {method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({enabled:alertToggle.dataset.enabled !== "true"})});
      const result = await response.json(); if (!response.ok) throw new Error(result.detail || "Could not update alert.");
      await reloadAlerts();
    } catch (error) { toast(String(error.message || "Could not update alert.")); }
    return;
  }
  const alertDelete = event.target.closest("[data-alert-delete]");
  if (alertDelete) {
    try {
      const response = await fetch("/api/alerts/" + alertDelete.dataset.alertDelete, {method:"DELETE"});
      if (!response.ok) throw new Error("Could not delete alert.");
      await reloadAlerts(); toast("Price alert deleted.");
    } catch (error) { toast(String(error.message || "Could not delete alert.")); }
    return;
  }
  const alertRead = event.target.closest("[data-alert-read]");
  if (alertRead) {
    try {
      const response = await fetch("/api/alerts/events/" + alertRead.dataset.alertRead + "/read", {method:"POST"});
      if (!response.ok) throw new Error("Could not mark alert as read.");
      await reloadAlerts();
    } catch (error) { toast(String(error.message || "Could not update alert history.")); }
    return;
  }
  if (event.target.closest("#paper-initialize")) {
    const feedback = $("#paper-init-feedback");
    feedback.textContent = "Initializing wallet from your saved stash…";
    try {
      const response = await fetch("/api/paper/initialize", {method:"POST"});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not initialize paper wallet.");
      state.paper = result; renderPaper(); feedback.textContent = "Paper wallet initialized. Your real stash remains unchanged.";
      toast("Paper wallet initialized.");
    } catch (error) { feedback.textContent = error.message; }
  }
});
document.addEventListener("pointerover", (event) => {
  const row = event.target.closest("#market-rows tr[data-preview-index]");
  if (!row || (event.relatedTarget && row.contains(event.relatedTarget))) return;
  renderItemPreview(Number(row.dataset.previewIndex));
});
document.addEventListener("focusin", (event) => {
  const row = event.target.closest("#market-rows tr[data-preview-index]");
  if (row) renderItemPreview(Number(row.dataset.previewIndex));
});
["#market-search","#category-filter","#kind-filter"].forEach((selector) => $(selector)?.addEventListener(selector === "#market-search" ? "input" : "change", renderMarket));
$("#scanner-threshold")?.addEventListener("change", loadScanner);
$("#opportunity-filter")?.addEventListener("change", renderOpportunityCockpit);
$("#refresh-button")?.addEventListener("click", refreshData);
// Mod observation and regex forms are bound by mod-lab.js to avoid duplicate submissions.
async function parsePastedItem() {
  const text = $("#item-text-import")?.value || "";
  if (!text.trim()) { $("#item-import-feedback").textContent = "Paste the copied item text first."; return; }
  try {
    const response = await fetch("/api/mods/parse-item", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({item_text:text})});
    const result = await response.json(); if (!response.ok) throw new Error(result.detail || "Could not parse item");
    const form = $("#mod-observation-form");
    form.elements.item_base.value = result.item_base;
    form.elements.item_name.value = result.item_name;
    form.elements.mods.value = result.mods.join("\n");
    $("#item-import-feedback").textContent = `Read ${result.rarity} item: ${result.mods.length} modifier candidates. Review and edit before saving.`;
  } catch (error) { $("#item-import-feedback").textContent = String(error.message); }
}

async function saveProfile(form, feedbackSelector, closeOnSuccess = false) {
  const feedback = $(feedbackSelector);
  const values = Object.fromEntries(new FormData(form).entries());
  for (const key of ["divine_orbs", "exalted_orbs", "chaos_orbs"]) {
    values[key] = Number(values[key]);
    if (!Number.isFinite(values[key]) || values[key] < 0 || values[key] > 1_000_000_000) {
      if (feedback) feedback.textContent = "Enter valid non-negative currency amounts.";
      return;
    }
  }
  try {
    const response = await fetch("/api/profile", {
      method: "PUT",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(values),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not save your inventory.");
    state.profile = result;
    renderData();
    if (feedback) feedback.textContent = "Inventory saved locally.";
    if (closeOnSuccess) $("#first-run-overlay").hidden = true;
    toast("Currency inventory saved.");
  } catch (error) {
    if (feedback) feedback.textContent = String(error.message || "Could not save inventory.");
  }
}
const riskForm = $("#paper-risk-form");
const riskPresets = {
  balanced: {
    reserve_mode: "amount", reserve_value: 25, max_position_divine: 15,
    max_invested_divine: 75, max_loss_per_position_divine: 3, max_open_positions: 8,
  },
  aggressive: {
    reserve_mode: "percent", reserve_value: 10, max_position_divine: 25,
    max_invested_divine: 90, max_loss_per_position_divine: 5, max_open_positions: 12,
  },
};
function applyRiskPreset(preset) {
  const values = riskPresets[preset];
  if (!values || !riskForm) return;
  for (const [key, value] of Object.entries(values)) riskForm.elements[key].value = value;
  const help = $("#reserve-value-help");
  if (help) help.textContent = values.reserve_mode === "percent"
    ? "This percentage of the total wallet value remains protected."
    : "This fixed Divine amount remains protected.";
}
riskForm?.elements.preset.addEventListener("change", (event) => {
  if (event.currentTarget.value !== "custom") applyRiskPreset(event.currentTarget.value);
});
riskForm?.addEventListener("input", (event) => {
  if (event.target.name && event.target.name !== "preset") riskForm.elements.preset.value = "custom";
});
riskForm?.elements.reserve_mode.addEventListener("change", () => {
  const help = $("#reserve-value-help");
  if (help) help.textContent = riskForm.elements.reserve_mode.value === "percent"
    ? "This percentage of the total wallet value remains protected."
    : "This fixed Divine amount remains protected.";
});
riskForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const payload = {
    preset: String(data.get("preset")),
    reserve_mode: String(data.get("reserve_mode")),
    reserve_value: Number(data.get("reserve_value")),
    max_position_divine: Number(data.get("max_position_divine")),
    max_invested_divine: Number(data.get("max_invested_divine")),
    max_loss_per_position_divine: Number(data.get("max_loss_per_position_divine")),
    max_open_positions: Number(data.get("max_open_positions")),
  };
  const feedback = $("#paper-risk-feedback");
  feedback.textContent = "Saving and validating risk limits…";
  try {
    const response = await fetch("/api/paper/risk-settings", {
      method: "PUT",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not save risk limits.");
    state.paper = {...(state.paper || {}), risk_settings: result};
    await loadPaper();
    renderSettings();
    feedback.textContent = "Risk limits saved. Existing positions and transaction history were not changed.";
    toast("Paper risk settings saved.");
  } catch (error) {
    feedback.textContent = String(error.message || "Could not save risk limits.");
  }
});
$("#fill-batch-from-slots")?.addEventListener("click", () => {
  const form = $("#crafting-ev-form");
  const slots = Number(form.elements.available_slots.value);
  const width = Number(form.elements.item_width.value);
  const height = Number(form.elements.item_height.value);
  const batchSize = Math.floor(slots / (width * height));
  if (!Number.isFinite(batchSize) || batchSize < 1) {
    $("#crafting-ev-feedback").textContent = "Enter enough free slots for at least one item. The helper uses your manual slot and item-size inputs.";
    return;
  }
  form.elements.batch_size.value = batchSize;
  $("#crafting-ev-feedback").textContent = "Batch size set to " + batchSize + " from your manual inventory dimensions. You can still override it.";
});

function renderCraftingMarketContext(context) {
  const rows = context?.price_observations || [];
  const rowHtml = rows.map((row) => {
    const premium = row.premium_vs_base_divine == null ? "—" : (Number(row.premium_vs_base_divine) >= 0 ? "+" : "") + Number(row.premium_vs_base_divine).toFixed(2) + " DIV";
    const divine = row.median_divine == null ? "—" : Number(row.median_divine).toFixed(2) + " DIV";
    return "<tr><td>" + escapeHtml(titleCase(row.price_kind)) + "</td><td>" + Number(row.median_price).toFixed(2) + " " + escapeHtml(row.price_currency) + "</td><td>" + divine + "</td><td>" + premium + "</td><td>" + Number(row.sample_count) + "</td><td>" + escapeHtml(row.source) + "<small class=\"table-subline\">" + escapeHtml(niceDate(row.observed_at)) + " · " + Number(row.age_hours).toFixed(1) + "h old</small></td></tr>";
  }).join("");
  const table = rows.length
    ? "<div class=\"table-wrap\"><table><thead><tr><th>PRICE TYPE</th><th>MEDIAN QUOTE</th><th>DIVINE VALUE</th><th>PREMIUM VS BASE</th><th>SAMPLES</th><th>SOURCE / OBSERVED</th></tr></thead><tbody>" + rowHtml + "</tbody></table></div>"
    : "<p class=\"settings-help\">No fresh exact-combination market observations are available. The calculator will not infer a price.</p>";
  return "<section class=\"crafting-market-context\"><div class=\"panel-head\"><div><h4>Observed market context</h4><p>" + escapeHtml(context?.league || "League unavailable") + " · exact base / tier / modifier match</p></div><span class=\"source-status\">" + escapeHtml(titleCase(context?.status || "unavailable")) + "</span></div>" + table + "<p class=\"settings-help\">" + escapeHtml(context?.interpretation || "Market observations are reference context only.") + " Listing prices are asking prices; completed trades are historical evidence. Neither supplies crafting odds or automatically changes expected sale inputs.</p></section>";
}

$("#crafting-ev-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const payload = craftingRequestFromForm(form);
  const feedback = $("#crafting-ev-feedback");
  const resultNode = $("#crafting-ev-result");
  feedback.textContent = "Calculating batch economics…";
  resultNode.hidden = true;
  try {
    const response = await fetch("/api/crafting/ev", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map((entry) => entry.msg).join("; ") : result.detail;
      throw new Error(detail || "Could not calculate batch EV.");
    }
    const roi = result.roi_pct == null ? "—" : Number(result.roi_pct).toFixed(2) + "%";
    const breakEven = result.break_even_hit_probability_pct == null ? "Not available" : Number(result.break_even_hit_probability_pct).toFixed(2) + "%";
    const money = (value) => Number(value).toFixed(2) + " DIV";
    const marketContextHtml = renderCraftingMarketContext(result.market_context);
    resultNode.innerHTML = `
      <div class="crafting-ev-metrics">
        <div><span>Batch cost</span><strong>${money(result.batch_cost_divine)}</strong></div>
        <div><span>Expected net profit</span><strong class="${result.expected_net_profit_batch_divine >= 0 ? "ev-positive" : "ev-negative"}">${money(result.expected_net_profit_batch_divine)}</strong></div>
        <div><span>Expected ROI</span><strong>${roi}</strong></div>
        <div><span>Probability of loss</span><strong>${Number(result.probability_of_loss_pct).toFixed(1)}%</strong></div>
        <div><span>Expected valuable hits</span><strong>${Number(result.expected_valuable_hits).toFixed(2)} / ${result.batch_size}</strong></div>
        <div><span>Break-even hit chance</span><strong>${breakEven}</strong></div>
      </div>
      <div class="crafting-ev-summary"><span>Expected sale per item: <b>${money(result.expected_sale_per_item_divine)}</b></span><span>Net per item: <b>${money(result.expected_net_profit_per_item_divine)}</b></span><span>Chance of target profit: <b>${Number(result.probability_of_target_profit_pct).toFixed(1)}%</b></span></div>
      <div class="crafting-ev-scenarios"><div><span>Downside</span><b>${escapeHtml(result.downside_outcome.label)} · ${money(result.downside_outcome.net_per_item_divine)} net / item</b></div><div><span>Upside</span><b>${escapeHtml(result.upside_outcome.label)} · ${money(result.upside_outcome.net_per_item_divine)} net / item</b></div></div>
      <div class="table-wrap"><table><thead><tr><th>OUTCOME</th><th>PROBABILITY</th><th>EXPECTED SALE</th><th>NET / ITEM</th><th>VALUABLE HIT</th></tr></thead><tbody>${result.outcomes.map((outcome) => `<tr><td>${escapeHtml(outcome.label)}</td><td>${Number(outcome.probability_pct).toFixed(2)}%</td><td>${money(outcome.expected_sale_divine)}</td><td>${money(outcome.net_per_item_divine)}</td><td>${outcome.is_valuable_hit ? "Yes" : "No"}</td></tr>`).join("")}</tbody></table></div>
      ${marketContextHtml}
      <p class="settings-help">Probability source: ${escapeHtml(result.probability_source)}. ${escapeHtml(result.data_basis)}</p>
      <p class="settings-help">${escapeHtml(result.listing_price_warning)}</p>`;
    resultNode.hidden = false;
    feedback.textContent = "Calculation complete. Results are estimates based only on the assumptions you entered.";
  } catch (error) {
    feedback.textContent = String(error.message || "Could not calculate batch EV.");
  }
});
function craftingOutcomeContainer() {
  return $("#crafting-ev-form .crafting-outcomes");
}
function reindexCraftingOutcomeRows() {
  const container = craftingOutcomeContainer();
  if (!container) return;
  const rows = [...container.querySelectorAll(".crafting-outcome-row")];
  rows.forEach((row, index) => {
    row.dataset.outcomeIndex = String(index);
    const names = [
      ["outcome_label_", "outcome_label_"],
      ["probability_pct_", "probability_pct_"],
      ["expected_sale_divine_", "expected_sale_divine_"],
    ];
    for (const [prefix, name] of names) {
      const field = row.querySelector(`[name^="${prefix}"]`);
      if (field) field.name = name + index;
    }
    const hit = row.querySelector('input[type="checkbox"]');
    if (hit) hit.name = "is_valuable_hit_" + index;
    const remove = row.querySelector("[data-remove-crafting-outcome]");
    if (remove) {
      remove.disabled = rows.length <= 2;
      remove.hidden = rows.length <= 2;
      remove.setAttribute("aria-label", "Remove outcome " + (index + 1));
    }
  });
  const add = $("#crafting-add-outcome");
  if (add) {
    add.disabled = rows.length >= 10;
    add.textContent = rows.length >= 10 ? "Maximum 10 outcomes" : "Add outcome (" + rows.length + "/10)";
  }
}
function addCraftingOutcome(outcome = {}) {
  const container = craftingOutcomeContainer();
  if (!container) return;
  const rows = container.querySelectorAll(".crafting-outcome-row");
  if (rows.length >= 10) return;
  const index = rows.length;
  const row = document.createElement("div");
  row.className = "crafting-outcome-row";
  row.dataset.outcomeIndex = String(index);
  const label = String(outcome.label || ("Outcome " + (index + 1)));
  const probability = Number(outcome.probability_pct ?? 0);
  const sale = Number(outcome.expected_sale_divine ?? 0);
  row.innerHTML = `
    <label>Outcome<input name="outcome_label_${index}" value="${escapeHtml(label)}" maxlength="80" required></label>
    <label>Chance %<input name="probability_pct_${index}" type="number" min="0" max="100" step="any" value="${probability}" required></label>
    <label>Expected sale (DIV)<input name="expected_sale_divine_${index}" type="number" min="0" step="any" value="${sale}" required></label>
    <label class="hit-toggle"><input name="is_valuable_hit_${index}" type="checkbox" ${outcome.is_valuable_hit ? "checked" : ""}> Valuable hit</label>
    <button class="outcome-remove" type="button" data-remove-crafting-outcome aria-label="Remove outcome ${index + 1}">Remove</button>`;
  const add = $("#crafting-add-outcome");
  container.insertBefore(row, add);
  reindexCraftingOutcomeRows();
}
function resetCraftingOutcomeRows(outcomes) {
  const container = craftingOutcomeContainer();
  if (!container) return;
  container.querySelectorAll(".crafting-outcome-row").forEach((row) => row.remove());
  const safeOutcomes = Array.isArray(outcomes) ? outcomes.slice(0, 10) : [];
  for (const outcome of safeOutcomes) addCraftingOutcome(outcome);
  while (container.querySelectorAll(".crafting-outcome-row").length < 2) {
    addCraftingOutcome();
  }
  reindexCraftingOutcomeRows();
}
craftingOutcomeContainer()?.addEventListener("click", (event) => {
  const remove = event.target.closest("[data-remove-crafting-outcome]");
  if (remove) {
    const rows = craftingOutcomeContainer().querySelectorAll(".crafting-outcome-row");
    if (rows.length <= 2) return;
    remove.closest(".crafting-outcome-row")?.remove();
    reindexCraftingOutcomeRows();
    return;
  }
  if (event.target.closest("#crafting-add-outcome")) addCraftingOutcome();
});
reindexCraftingOutcomeRows();

function craftingRequestFromForm(form) {
  const data = new FormData(form);
  const outcomes = [...form.querySelectorAll(".crafting-outcome-row")].map((row) => ({
    label: String(row.querySelector('[name^="outcome_label_"]')?.value || "").trim(),
    probability_pct: Number(row.querySelector('[name^="probability_pct_"]')?.value),
    expected_sale_divine: Number(row.querySelector('[name^="expected_sale_divine_"]')?.value),
    is_valuable_hit: Boolean(row.querySelector('input[type="checkbox"]')?.checked),
  }));
  return {
    item_family: String(data.get("item_family")),
    item_base: String(data.get("item_base") || "").trim(),
    tier: Number(data.get("tier")),
    target_mod_combo: String(data.get("target_mod_combo") || "").trim() || null,
    target_mods: String(data.get("target_mods") || "").split(String.fromCharCode(10)).map((mod) => mod.trim()).filter(Boolean),
    batch_size: Number(data.get("batch_size")),
    base_cost_divine: Number(data.get("base_cost_divine")),
    crafting_cost_divine: Number(data.get("crafting_cost_divine")),
    target_profit_per_item_divine: Number(data.get("target_profit_per_item_divine")),
    probability_source: String(data.get("probability_source") || "Manual assumption").trim(),
    outcomes,
  };
}
async function loadSavedCraftingRecipes() {
  const select = $("#crafting-saved-recipes");
  if (!select) return;
  try {
    const response = await fetch("/api/crafting/recipes");
    if (!response.ok) throw new Error("Could not load saved strategies.");
    state.savedCraftingRecipes = await response.json();
    select.innerHTML = state.savedCraftingRecipes.map((recipe) => `<option value="${recipe.id}">${escapeHtml(recipe.name)} · ${escapeHtml(recipe.request.item_family)} · T${recipe.request.tier} · ${escapeHtml(recipe.request.item_base)}</option>`).join("");
  } catch (error) {
    $("#crafting-recipe-feedback").textContent = error.message || "Saved strategies unavailable.";
  }
}
function selectedCraftingRecipes() {
  const select = $("#crafting-saved-recipes");
  const ids = [...(select?.selectedOptions || [])].map((option) => Number(option.value));
  return state.savedCraftingRecipes.filter((recipe) => ids.includes(recipe.id));
}
function loadCraftingRecipeIntoForm(recipe) {
  const form = $("#crafting-ev-form");
  const request = recipe.request;
  form.elements.item_family.value = request.item_family;
  form.elements.item_base.value = request.item_base;
  form.elements.tier.value = request.tier;
  form.elements.target_mod_combo.value = request.target_mod_combo || "";
  form.elements.target_mods.value = (request.target_mods || []).join(String.fromCharCode(10));
  form.elements.batch_size.value = request.batch_size;
  form.elements.base_cost_divine.value = request.base_cost_divine;
  form.elements.crafting_cost_divine.value = request.crafting_cost_divine;
  form.elements.target_profit_per_item_divine.value = request.target_profit_per_item_divine;
  form.elements.probability_source.value = request.probability_source;
  resetCraftingOutcomeRows(request.outcomes || []);
  $("#crafting-strategy-name").value = recipe.name;
}
$("#crafting-save-strategy")?.addEventListener("click", async () => {
  const form = $("#crafting-ev-form");
  if (!form.reportValidity()) return;
  const name = $("#crafting-strategy-name").value.trim();
  const feedback = $("#crafting-recipe-feedback");
  if (!name) { feedback.textContent = "Enter a strategy name first."; return; }
  feedback.textContent = "Saving strategy…";
  try {
    const response = await fetch("/api/crafting/recipes", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({name, request: craftingRequestFromForm(form)}),
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map((entry) => entry.msg).join("; ") : result.detail;
      throw new Error(detail || "Could not save strategy.");
    }
    feedback.textContent = "Strategy saved locally. Saving an existing name updates that strategy.";
    await loadSavedCraftingRecipes();
    const select = $("#crafting-saved-recipes");
    if (select) for (const option of select.options) option.selected = Number(option.value) === result.id;
    toast("Crafting strategy saved.");
  } catch (error) { feedback.textContent = String(error.message || "Could not save strategy."); }
});
$("#crafting-load-strategy")?.addEventListener("click", () => {
  const selected = selectedCraftingRecipes();
  if (selected.length !== 1) { $("#crafting-recipe-feedback").textContent = "Select exactly one strategy to load."; return; }
  loadCraftingRecipeIntoForm(selected[0]);
  $("#crafting-recipe-feedback").textContent = "Loaded " + selected[0].name + ". Review assumptions before calculating.";
});
$("#crafting-compare-strategies")?.addEventListener("click", async () => {
  const selected = selectedCraftingRecipes();
  const feedback = $("#crafting-recipe-feedback");
  if (selected.length < 2 || selected.length > 4) { feedback.textContent = "Select between two and four strategies to compare."; return; }
  feedback.textContent = "Calculating selected strategies…";
  try {
    const results = await Promise.all(selected.map(async (recipe) => {
      const response = await fetch("/api/crafting/ev", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(recipe.request)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not calculate " + recipe.name);
      return {recipe, result};
    }));
    const fields = [
      ["Item", (r) => r.recipe.request.item_base + " · " + r.recipe.request.item_family + " T" + r.recipe.request.tier],
      ["Batch size", (r) => r.result.batch_size],
      ["Unit cost", (r) => Number(r.result.unit_cost_divine).toFixed(2) + " DIV"],
      ["Batch cost", (r) => Number(r.result.batch_cost_divine).toFixed(2) + " DIV"],
      ["Expected net profit", (r) => Number(r.result.expected_net_profit_batch_divine).toFixed(2) + " DIV"],
      ["Expected ROI", (r) => r.result.roi_pct == null ? "—" : Number(r.result.roi_pct).toFixed(2) + "%"],
      ["Probability of loss", (r) => Number(r.result.probability_of_loss_pct).toFixed(1) + "%"],
      ["Valuable hit chance", (r) => Number(r.result.valuable_hit_probability_pct).toFixed(1) + "%"],
      ["Expected hits", (r) => Number(r.result.expected_valuable_hits).toFixed(2)],
      ["Break-even hit chance", (r) => r.result.break_even_hit_probability_pct == null ? "—" : Number(r.result.break_even_hit_probability_pct).toFixed(2) + "%"],
    ];
    $("#crafting-recipe-comparison").innerHTML = `<div class="panel-head"><div><h4>Strategy comparison</h4><p>All values use each saved strategy’s own manual probability and resale assumptions.</p></div></div><div class="table-wrap"><table class="comparison-table"><thead><tr><th>METRIC</th>${results.map((r) => `<th>${escapeHtml(r.recipe.name)}</th>`).join("")}</tr></thead><tbody>${fields.map(([label, getter]) => `<tr><th>${escapeHtml(label)}</th>${results.map((r) => `<td>${escapeHtml(getter(r))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    $("#crafting-recipe-comparison").hidden = false;
    feedback.textContent = "Compared " + selected.length + " saved strategies.";
  } catch (error) { feedback.textContent = String(error.message || "Could not compare strategies."); }
});
$("#crafting-delete-strategies")?.addEventListener("click", async () => {
  const selected = selectedCraftingRecipes();
  const feedback = $("#crafting-recipe-feedback");
  if (!selected.length) { feedback.textContent = "Select one or more strategies to delete."; return; }
  try {
    for (const recipe of selected) {
      const response = await fetch("/api/crafting/recipes/" + recipe.id, {method:"DELETE"});
      if (!response.ok) throw new Error("Could not delete " + recipe.name);
    }
    $("#crafting-recipe-comparison").hidden = true;
    feedback.textContent = "Selected strategies deleted.";
    await loadSavedCraftingRecipes();
  } catch (error) { feedback.textContent = String(error.message || "Could not delete strategies."); }
});
$("#watchlist-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget; const data = new FormData(form);
  const discountValue = String(data.get("min_discount_pct") || "").trim();
  const payload = {watch_type:String(data.get("watch_type") || "item"),item_query:String(data.get("item_query") || "").trim(),league:String(data.get("league") || "").trim(),target_divine:Number(data.get("target_divine")),min_discount_pct:discountValue ? Number(discountValue) : null,max_age_hours:Number(data.get("max_age_hours") || 24),price_kind:String(data.get("price_kind") || "any")};
  const feedback = $("#watchlist-feedback"); feedback.textContent = "Saving watch…";
  try {
    const response = await fetch("/api/alerts", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const result = await response.json(); if (!response.ok) throw new Error(result.detail || "Could not save watch.");
    form.elements.item_query.value = ""; form.elements.target_divine.value = ""; form.elements.min_discount_pct.value = "";
    feedback.textContent = "Watch saved. It will use the next qualifying observation; no extra polling was started.";
    await reloadAlerts(); toast("Watchlist entry saved.");
  } catch (error) { feedback.textContent = String(error.message || "Could not save watch."); }
});
$("#watchlist-form")?.elements.watch_type.addEventListener("change", (event) => {
  const currency = event.target.value === "currency";
  $("#watchlist-name-label").childNodes[0].textContent = currency ? "Currency name contains" : "Item name contains";
  $("#watchlist-form").elements.item_query.placeholder = currency ? "e.g. Divine Orb" : "e.g. Temporalis";
});
$("#price-alert-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const payload = {
    item_query: String(data.get("item_query") || "").trim(),
    league: String(data.get("league") || "").trim(),
    target_divine: Number(data.get("target_divine")),
    max_age_hours: Number(data.get("max_age_hours") || 24),
    price_kind: String(data.get("price_kind") || "any"),
    item_base: String(data.get("item_base") || "").trim(),
    item_family: String(data.get("item_family") || ""),
    tier: data.get("tier") ? Number(data.get("tier")) : null,
    mods: String(data.get("mods") || "").split("\n").map((mod) => mod.trim()).filter(Boolean),
    mods_match: String(data.get("mods_match") || "contains"),
    expires_in_days: data.get("expires_in_days") ? Number(data.get("expires_in_days")) : null,
  };
  const feedback = $("#price-alert-feedback");
  feedback.textContent = "Saving alert…";
  try {
    const response = await fetch("/api/alerts", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not save alert.");
    form.elements.item_query.value = "";
    form.elements.item_base.value = "";
    form.elements.item_family.value = "";
    form.elements.tier.value = "";
    form.elements.mods.value = "";
    form.elements.target_divine.value = "";
    feedback.textContent = "Alert saved. It will only react to new, fresh observations in this league.";
    await reloadAlerts();
    toast("Price alert saved.");
  } catch (error) { feedback.textContent = String(error.message || "Could not save alert."); }
});
$("#alerts-enable-notifications")?.addEventListener("click", async () => {
  if (!("Notification" in window)) {
    $("#alerts-notification-status").textContent = "This desktop host does not expose the browser notification API.";
    toast("Desktop notifications are unavailable in this app host.");
    return;
  }
  try {
    const permission = await Notification.requestPermission();
    $("#alerts-notification-status").textContent = permission === "granted" ? "Notifications are allowed for this app."
      : permission === "denied" ? "Notifications are blocked in Windows/app permissions." : "Notification permission was not granted.";
  } catch {
    $("#alerts-notification-status").textContent = "Could not request notification permission from this app host.";
  }
});
$("#alerts-test")?.addEventListener("click", () => {
  const results = [];
  if (state.settings?.notifications_enabled) {
    if (!("Notification" in window)) results.push("desktop notifications unavailable in this host");
    else if (Notification.permission === "granted") {
      try {
        const notification = new Notification("PoE 2 Market Terminal · Test", {body:"Notifications are working while the app is running."});
        notification.onclick = () => { window.focus(); setView("alerts"); notification.close(); };
        results.push("notification sent");
      } catch { results.push("notification delivery blocked by host"); }
    } else results.push("allow notifications first");
  } else results.push("notifications are switched off in Settings");
  if (state.settings?.sound_enabled) results.push(playAlertSound() ? "sound test started" : "sound unavailable in this host");
  else results.push("sound is switched off in Settings");
  toast("Alert test: " + results.join(" · ") + ".");
});
$("#app-settings-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const payload = {
    league_selection: String(data.get("league_selection") || "current"),
    game_mode: String(data.get("game_mode") || "softcore"),
    hotkey: String(data.get("hotkey") || ""),
    notifications_enabled: form.elements.notifications_enabled.checked,
    sound_enabled: form.elements.sound_enabled.checked,
    experience_mode: String(data.get("experience_mode") || "guided"),
    league_start_guide_enabled: form.elements.league_start_guide_enabled.checked,
  };
  const feedback = $("#app-settings-feedback");
  feedback.textContent = "Saving settings…";
  try {
    const response = await fetch("/api/settings", {
      method: "PUT",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not save settings.");
    state.settings = result;
    renderSettings();
    // A league change affects scanner, portfolio valuation, regime and currency views.
    // Reload the dependent workspaces immediately instead of leaving stale league data visible.
    await refreshData();
    feedback.textContent = result.hotkey_status === "restart_required"
      ? "Settings saved. Restart the Windows app to activate the new hotkey."
      : "Settings saved locally.";
    toast("Application settings saved.");
  } catch (error) {
    feedback.textContent = String(error.message || "Could not save settings.");
  }
});
$("#first-run-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  saveProfile(event.currentTarget, "#first-run-feedback", true);
});
$("#profile-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  saveProfile(event.currentTarget, "#profile-feedback");
});


$("#database-restore-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const file = form.elements.backup.files?.[0];
  const feedback = $("#database-restore-feedback");
  if (!file) {
    feedback.textContent = "Choose a database backup file first.";
    return;
  }
  if (!window.confirm("Restore this backup? Current local data will be replaced. A safety backup will be created automatically.")) {
    return;
  }
  feedback.textContent = "Validating backup and creating a safety copy…";
  try {
    const response = await fetch("/api/data/restore", {
      method: "POST",
      headers: {"Content-Type": "application/octet-stream"},
      body: file,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Database restore failed.");
    feedback.textContent = result.safety_backup
      ? "Database restored. Previous data saved as " + result.safety_backup
      : "Database restored.";
    form.reset();
    await refreshData();
    await loadResearchQueue();
    toast("Database restore completed.");
  } catch (error) {
    feedback.textContent = String(error.message || "Database restore failed.");
  }
});


$("#paper-trade-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const feedback = $("#paper-trade-feedback");
  const payload = {
    action: data.get("action"),
    item_name: String(data.get("item_name")).trim(),
    quantity: Number(data.get("quantity")),
    unit_price: Number(data.get("unit_price")),
    price_currency: data.get("price_currency"),
  };
  feedback.textContent = "Booking simulated trade…";
  try {
    const response = await fetch("/api/paper/trades", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Trade rejected.");
    state.paper = result.portfolio;
    renderPaper();
    feedback.textContent = `${titleCase(payload.action)} booked · ${Number(result.trade.total_divine).toFixed(2)} DIV equivalent.`;
    toast("Paper trade booked.");
    if (payload.action === "buy") {
      form.elements.action.value = "buy";
    }
  } catch (error) {
    feedback.textContent = error.message;
  }
});
async function runPriceCheck(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const feedback = $("#price-check-feedback");
  feedback.textContent = "Reading item text…";
  try {
    const response = await fetch("/api/price-check/prepare", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({item_text: data.get("item_text"), league: state.settings?.active_league || data.get("league")}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not analyse item.");
    const panel = $("#price-check-result");
    panel.className = "observation-list";
    panel.innerHTML = `<div class="observation-row"><div><div class="observation-name">${escapeHtml(result.item_name)}</div><div class="observation-meta">${escapeHtml(result.rarity)} · ${escapeHtml(result.item_base)}</div></div><div class="observation-price">ITEM READ</div></div><p class="observation-meta">Modifier candidates — verify them against the item:</p><div class="mod-combo">${result.mods.map((mod) => `<span>${escapeHtml(mod)}</span>`).join("") || "<span>No modifiers detected</span>"}</div><p class="observation-meta">${escapeHtml(result.note)}</p>`;
    const link = $("#price-check-trade-link");
    link.href = result.trade_url;
    link.hidden = false;
    const listing = $("#price-listing-form");
    listing.elements.item_name.value = result.item_name;
    listing.elements.item_base.value = result.item_base;
    listing.elements.league.value = result.league;
    listing.elements.item_family.value = result.item_family || "equipment";
    listing.dataset.item_family = result.item_family || "equipment";
    listing.dataset.mods = JSON.stringify(result.mods || []);
    listing.dataset.tier = result.tier == null ? "" : String(result.tier);
    feedback.textContent = "Item parsed. Open the trade site, compare the matching listings, then save a verified asking price below.";
  } catch (error) {
    feedback.textContent = String(error.message || "Price check failed.");
  }
}
$("#price-check-form")?.addEventListener("submit", runPriceCheck);
$("#price-sniper-evaluate")?.addEventListener("click", async () => {
  const form = $("#price-listing-form");
  const data = Object.fromEntries(new FormData(form).entries());
  const optionalNumber = (name) => {
    const value = String(data[name] ?? "").trim();
    return value === "" ? null : Number(value);
  };
  data.price_amount = Number(data.price_amount);
  data.mods = JSON.parse(form.dataset.mods || "[]");
  data.item_family = form.dataset.item_family || data.item_family || "equipment";
  data.tier = form.dataset.tier ? Number(form.dataset.tier) : (data.tier ? Number(data.tier) : null);
  data.sale_price = optionalNumber("sale_price");
  data.additional_cost_divine = Number(data.additional_cost_divine || 0);
  data.fee_pct = optionalNumber("fee_pct");
  data.fixed_fee_sale_currency = optionalNumber("fixed_fee_sale_currency");
  const feedback = $("#price-listing-feedback");
  const resultNode = $("#price-sniper-result");
  feedback.textContent = "Reviewing exact market and modifier evidence…";
  resultNode.hidden = true;
  try {
    const response = await fetch("/api/price-check/review", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail)
        ? result.detail.map((entry) => entry.msg).join("; ")
        : result.detail;
      throw new Error(detail || "Could not review this candidate.");
    }
    const sniper = result.sniper;
    const renderComparison = (label, row, deviation) => {
      if (!row) return "<div><span>" + label + "</span><strong>NO MATCHING HISTORY</strong></div>";
      const delta = deviation == null ? "—" : (deviation > 0 ? "+" : "") + deviation.toFixed(1) + "%";
      return "<div><span>" + label + " · " + row.sample_count + " samples</span><strong>" +
        Number(row.median).toFixed(3) + " " + escapeHtml(data.price_currency) +
        "</strong><small>Range " + Number(row.minimum).toFixed(3) + "–" +
        Number(row.maximum).toFixed(3) + " · candidate vs median " + delta + "</small></div>";
    };
    const modRows = result.mod_intelligence.matches.map((row) => {
      const native = Number(row.median_price).toFixed(3) + " " + escapeHtml(row.price_currency);
      const divine = row.median_divine == null ? "DIV value unavailable" : Number(row.median_divine).toFixed(3) + " DIV";
      return "<div><span>" + escapeHtml(row.price_kind.replaceAll("_", " ")) + " · " +
        row.sample_count + " samples</span><strong>" + native + "</strong><small>" +
        divine + " · range " + Number(row.min_price).toFixed(3) + "–" +
        Number(row.max_price).toFixed(3) + " " + escapeHtml(row.price_currency) + "</small></div>";
    }).join("");
    const profit = result.profit_scenario;
    let profitHtml = "<p class='settings-help'>" + escapeHtml(profit.message) + "</p>";
    if (profit.status === "missing_fx") {
      profitHtml += "<p class='settings-help'>Missing fresh FX: " +
        escapeHtml(profit.missing_fx_currencies.join(", ")) + "</p>";
    } else if (profit.gross_profit_total_divine != null) {
      const money = (value) => value == null ? "—" : Number(value).toFixed(3) + " DIV";
      profitHtml = "<div class='price-sniper-grid'>" +
        "<div><span>Gross profit / item</span><strong>" + money(profit.gross_profit_per_item_divine) + "</strong></div>" +
        "<div><span>Gross total</span><strong>" + money(profit.gross_profit_total_divine) + "</strong></div>" +
        "<div><span>Net profit / item</span><strong>" + money(profit.net_profit_per_item_divine) + "</strong></div>" +
        "<div><span>Net total</span><strong>" + money(profit.net_profit_total_divine) + "</strong></div></div>" +
        "<p class='settings-help'>" + escapeHtml(profit.message) + " " +
        escapeHtml(profit.sale_price_warning || "") + "</p>";
    }
    resultNode.innerHTML =
      "<div class='price-sniper-verdict'><b>" + escapeHtml(sniper.verdict.replaceAll("_", " ").toUpperCase()) +
      "</b><p>" + escapeHtml(sniper.explanation) + "</p></div>" +
      "<h4>Listing Sniper</h4><div class='price-sniper-grid'>" +
      renderComparison("Asking-listing median", sniper.comparisons.listing, sniper.deviation_pct.listing) +
      renderComparison("Completed-trade median", sniper.comparisons.completed_trade, sniper.deviation_pct.completed_trade) +
      "</div><h4>Mod Intelligence · exact combination</h4>" +
      (modRows || "<p class='settings-help'>" + escapeHtml(result.mod_intelligence.message) + "</p>") +
      "<p class='settings-help'>" + escapeHtml(result.mod_intelligence.matching_policy) +
      " Maximum age: " + result.mod_intelligence.max_age_hours + "h.</p>" +
      "<h4>Profit Calculator</h4>" + profitHtml +
      "<p class='settings-help'>" + escapeHtml(result.review_policy) + "</p>";
    resultNode.hidden = false;
    feedback.textContent = "Review complete. Saving the visible asking price remains a separate action.";
  } catch (error) {
    feedback.textContent = String(error.message || "Could not review this candidate.");
  }
});

$("#price-listing-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget).entries());
  data.price_amount = Number(data.price_amount);
  const listingForm = event.currentTarget;
  data.mods = JSON.parse(listingForm.dataset.mods || "[]");
  data.item_family = listingForm.dataset.item_family || data.item_family || "equipment";
  data.tier = listingForm.dataset.tier ? Number(listingForm.dataset.tier) : (data.tier ? Number(data.tier) : null);
  const feedback = $("#price-listing-feedback");
  feedback.textContent = "Saving verified listing…";
  try {
    const response = await fetch("/api/price-check/observations", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not save listing.");
    feedback.textContent = "Listing saved with source and timestamp. It is not marked as a completed sale.";
    await refreshData();
    toast("Verified asking price saved to market history.");
  } catch (error) {
    feedback.textContent = String(error.message || "Could not save listing.");
  }
});

const copiedItemText = new URLSearchParams(window.location.search).get("price_check");
if (copiedItemText) {
  const itemField = $("#price-check-item-text");
  if (itemField) {
    itemField.value = copiedItemText;
    $("#price-check-form")?.requestSubmit();
    window.history.replaceState({}, document.title, window.location.pathname);
  }
}
refreshData();
loadSavedCraftingRecipes();
loadResearchQueue();
loadWorkerStatus();
window.setInterval(refreshData, 60000);
window.setInterval(loadWorkerStatus, 60000);


// Manual fee-aware profit scenario. No fee schedule is assumed by the application.
$("#profit-calculator-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const optionalNumber = (name) => {
    const value = String(data.get(name) ?? "").trim();
    return value === "" ? null : Number(value);
  };
  const payload = {
    buy_price: Number(data.get("buy_price")),
    buy_currency: String(data.get("buy_currency")),
    sale_price: Number(data.get("sale_price")),
    sale_currency: String(data.get("sale_currency")),
    quantity: Number(data.get("quantity")),
    additional_cost_divine: Number(data.get("additional_cost_divine")),
    fee_pct: optionalNumber("fee_pct"),
    fixed_fee_sale_currency: optionalNumber("fixed_fee_sale_currency"),
    sale_price_basis: String(data.get("sale_price_basis")),
  };
  const feedback = $("#profit-calculator-feedback");
  const resultNode = $("#profit-calculator-result");
  feedback.textContent = "Calculating with fresh stored currency rates…";
  resultNode.hidden = true;
  try {
    const response = await fetch("/api/profit/calculate", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail)
        ? result.detail.map((entry) => entry.msg).join("; ")
        : result.detail;
      throw new Error(detail || "Could not calculate profit.");
    }
    if (result.status === "missing_fx") {
      resultNode.innerHTML = "<p class='settings-help'>" + escapeHtml(result.message) + "</p>";
    } else {
      const money = (value) => value == null ? "—" : Number(value).toFixed(3) + " DIV";
      const netClass = result.net_profit_total_divine == null
        ? ""
        : result.net_profit_total_divine >= 0 ? "ev-positive" : "ev-negative";
      resultNode.innerHTML = `
        <div class="profit-result-grid">
          <div><span>Gross profit / item</span><strong>${money(result.gross_profit_per_item_divine)}</strong></div>
          <div><span>Gross total</span><strong>${money(result.gross_profit_total_divine)}</strong></div>
          <div><span>Fees / item</span><strong>${money(result.fee_per_item_divine)}</strong></div>
          <div><span>Net profit / item</span><strong class="${netClass}">${money(result.net_profit_per_item_divine)}</strong></div>
          <div><span>Net total</span><strong class="${netClass}">${money(result.net_profit_total_divine)}</strong></div>
          <div><span>Break-even sale price</span><strong>${money(result.break_even_sale_price_divine)}</strong></div>
        </div>
        <p class="settings-help">${escapeHtml(result.message)} FX window: maximum 24 hours. ${escapeHtml(result.sale_price_warning)}</p>
      `;
    }
    resultNode.hidden = false;
    feedback.textContent = result.status === "missing_fx"
      ? "No result shown because a fresh currency rate is missing."
      : "Scenario calculated. Only the values you entered are included.";
  } catch (error) {
    feedback.textContent = String(error.message || "Could not calculate profit.");
  }
});

function farmRewardRows() {
  return $("#farm-reward-rows");
}
function addFarmRewardRow() {
  const container = farmRewardRows();
  if (!container || container.querySelectorAll(".farm-reward-row").length >= 30) return;
  const row = document.createElement("div");
  row.className = "farm-reward-row";
  row.innerHTML = '<label>Reward name<input name="reward_name" required maxlength="120"></label><label>Total quantity<input name="reward_quantity" type="number" min="0" step="any" value="1" required></label><label>Unit value (DIV)<input name="reward_unit_value" type="number" min="0" step="any" placeholder="Unknown"></label><label>Value basis<select name="reward_value_basis"><option value="unknown">Unknown</option><option value="listing">Asking listing</option><option value="completed_trade">Completed trade</option><option value="manual_estimate">Manual estimate</option></select></label><button class="outcome-remove" type="button" data-remove-farm-reward aria-label="Remove reward">Remove</button>';
  container.append(row);
  $("#farm-add-reward").disabled = container.querySelectorAll(".farm-reward-row").length >= 30;
}
$("#farm-add-reward")?.addEventListener("click", addFarmRewardRow);
farmRewardRows()?.addEventListener("click", (event) => {
  const remove = event.target.closest("[data-remove-farm-reward]");
  if (!remove) return;
  const container = farmRewardRows();
  if (container.querySelectorAll(".farm-reward-row").length <= 1) return;
  remove.closest(".farm-reward-row")?.remove();
  $("#farm-add-reward").disabled = false;
});
$("#farm-research-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const names = data.getAll("reward_name");
  const quantities = data.getAll("reward_quantity");
  const values = data.getAll("reward_unit_value");
  const bases = data.getAll("reward_value_basis");
  const rewards = names.map((name, index) => ({
    name: String(name).trim(),
    quantity: Number(quantities[index]),
    unit_value_divine: values[index] === "" ? null : Number(values[index]),
    value_basis: String(bases[index]),
  }));
  const payload = {
    activity_name: String(data.get("activity_name")).trim(),
    league: String(data.get("league")).trim(),
    runs_completed: Number(data.get("runs_completed")),
    duration_minutes: data.get("duration_minutes") === "" ? null : Number(data.get("duration_minutes")),
    entry_cost_per_run_divine: Number(data.get("entry_cost_per_run_divine")),
    additional_cost_total_divine: Number(data.get("additional_cost_total_divine")),
    rewards,
  };
  const feedback = $("#farm-research-feedback");
  const resultNode = $("#farm-research-result");
  feedback.textContent = "Calculating measured sample…";
  resultNode.hidden = true;
  try {
    const runUrl = editingFarmRunId == null ? "/api/farm-research/runs" : "/api/farm-research/runs/" + editingFarmRunId;
    const response = await fetch(runUrl, {
      method: editingFarmRunId == null ? "POST" : "PUT",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const saved = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(saved.detail) ? saved.detail.map((entry) => entry.msg).join("; ") : saved.detail;
      throw new Error(detail || "Could not save farm sample.");
    }
    const result = saved.result;
    const money = (value) => value == null ? "Unavailable" : Number(value).toFixed(3) + " DIV";
    resultNode.innerHTML = `
      <div class="crafting-ev-metrics">
        <div><span>Total cost</span><strong>${money(result.total_cost_divine)}</strong></div>
        <div><span>Known reward value</span><strong>${money(result.known_reward_value_divine)}</strong></div>
        <div><span>Net sample result</span><strong class="${result.net_result_divine == null ? "" : result.net_result_divine >= 0 ? "ev-positive" : "ev-negative"}">${money(result.net_result_divine)}</strong></div>
        <div><span>Net per run</span><strong>${money(result.net_per_run_divine)}</strong></div>
        <div><span>Net per hour</span><strong>${money(result.net_per_hour_divine)}</strong></div>
        <div><span>ROI</span><strong>${result.roi_pct == null ? "Unavailable" : Number(result.roi_pct).toFixed(2) + "%"}</strong></div>
      </div>
      <p class="settings-help">${result.valuation_complete ? "All non-zero reward rows have a value." : "Net result withheld because these rewards are not priced: " + escapeHtml(result.unpriced_rewards.join(", "))}</p>
      <div class="table-wrap"><table><thead><tr><th>REWARD</th><th>QUANTITY</th><th>UNIT VALUE</th><th>KNOWN TOTAL</th><th>VALUE BASIS</th></tr></thead><tbody>${result.reward_rows.map((reward) => `<tr><td>${escapeHtml(reward.name)}</td><td>${Number(reward.quantity).toLocaleString()}</td><td>${money(reward.unit_value_divine)}</td><td>${money(reward.total_value_divine)}</td><td>${escapeHtml(titleCase(reward.value_basis))}</td></tr>`).join("")}</tbody></table></div>
      <p class="settings-help">${escapeHtml(result.price_basis_warning)}</p>
      <ul class="settings-help">${result.limitations.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
    resultNode.hidden = false;
    feedback.textContent = "Farm sample saved to local history. No future drop probabilities were inferred.";
    editingFarmRunId = null;
    $("#farm-save-sample").textContent = "Save sample";
    $("#farm-cancel-edit").hidden = true;
    await loadFarmResearchHistory();
  } catch (error) {
    feedback.textContent = String(error.message || "Could not calculate farm sample.");
  }
});


let editingFarmRunId = null;

async function loadFarmResearchSummary() {
  const summary = $("#farm-research-summary");
  if (!summary) return;
  try {
    const response = await fetch("/api/farm-research/summary");
    const groups = await response.json();
    if (!response.ok) throw new Error(groups.detail || "Could not load repeated farm sample analysis.");
    if (!groups.length) {
      summary.innerHTML = '<p class="settings-help">Save completed samples to compare repeated results for the same activity and league.</p>';
      return;
    }
    const money = (value) => value == null
      ? "Unavailable"
      : (Number(value) > 0 ? "+" : "") + Number(value).toFixed(3) + " DIV";
    summary.innerHTML = groups.map((group) => {
      const interval = group.confidence_interval_95;
      const intervalText = interval
        ? "95% interval across saved batch means: " + money(interval.lower) + " to " + money(interval.upper) + "."
        : "Need at least 5 fully priced saved batches for an interval (" + group.priced_sample_count + "/5 available).";
      return '<section class="farm-summary-group">' +
        '<div class="panel-head"><div><h4>' + escapeHtml(group.activity_name) + '</h4>' +
        '<p>' + escapeHtml(group.league) + ' · ' + group.sample_count + ' saved batches · ' +
        group.priced_sample_count + ' fully priced · ' + group.total_runs_recorded + ' recorded runs</p>' +
        '<p class="settings-help">Price basis: ' + escapeHtml(group.valuation_basis) + '</p></div>' +
        '<span class="source-status">' + (interval ? "REPEATED SAMPLE" : "MORE DATA NEEDED") + '</span></div>' +
        '<div class="crafting-ev-metrics">' +
        '<div><span>Mean net / run</span><strong>' + money(group.mean_net_per_run_divine) + '</strong></div>' +
        '<div><span>Median net / run</span><strong>' + money(group.median_net_per_run_divine) + '</strong></div>' +
        '<div><span>Observed range</span><strong>' + money(group.min_net_per_run_divine) + ' – ' + money(group.max_net_per_run_divine) + '</strong></div>' +
        '</div><p class="settings-help">' + escapeHtml(intervalText) + ' ' +
        group.unpriced_sample_count + ' incomplete/unpriced samples excluded from the statistics.</p>' +
        '<p class="settings-help">This describes variation between your saved batch samples. It is not a forecast, drop-rate estimate or guarantee for future runs.</p></section>';
    }).join("");
  } catch (error) {
    summary.innerHTML = '<p class="settings-help">' + escapeHtml(String(error.message || "Could not load repeated farm sample analysis.")) + "</p>";
  }
}

async function loadFarmResearchHistory() {
  const history = $("#farm-research-history");
  const count = $("#farm-history-count");
  if (!history || !count) return;
  try {
    const response = await fetch("/api/farm-research/runs");
    const rows = await response.json();
    if (!response.ok) throw new Error(rows.detail || "Could not load saved farm samples.");
    await loadFarmResearchSummary();
    count.textContent = rows.length + (rows.length === 1 ? " sample" : " samples");
    if (!rows.length) {
      history.innerHTML = '<p class="settings-help">No saved samples yet. Save a completed farm sample to build your own history.</p>';
      return;
    }
    const money = (value) => value == null ? "Unavailable" : Number(value).toFixed(3) + " DIV";
    history.innerHTML = rows.map((run) =>
      '<article class="farm-history-row">' +
        '<div class="farm-history-main"><strong>' + escapeHtml(run.activity_name) + '</strong>' +
        '<span>' + escapeHtml(run.league) + ' · ' + run.runs_completed + ' runs · ' +
        (run.request.duration_minutes == null ? "duration not recorded" : Number(run.request.duration_minutes).toFixed(0) + " min") + '</span>' +
        '<small>Saved ' + escapeHtml(new Date(run.updated_at).toLocaleString()) + '</small></div>' +
        '<div class="farm-history-result"><span>Net sample result</span><strong>' + money(run.net_result_divine) + '</strong></div>' +
        '<div class="farm-history-actions"><button type="button" class="button button-secondary" data-edit-farm-run="' + run.id + '">Edit</button>' +
        '<button type="button" class="button button-secondary" data-delete-farm-run="' + run.id + '">Delete</button></div></article>'
    ).join("");
  } catch (error) {
    history.innerHTML = '<p class="settings-help">' + escapeHtml(String(error.message || "Could not load saved samples.")) + "</p>";
  }
}

function cancelFarmResearchEdit() {
  editingFarmRunId = null;
  $("#farm-research-form").reset();
  $("#farm-reward-rows").innerHTML = "";
  addFarmRewardRow();
  $("#farm-save-sample").textContent = "Save sample";
  $("#farm-cancel-edit").hidden = true;
  $("#farm-research-feedback").textContent = "";
}

$("#farm-cancel-edit")?.addEventListener("click", cancelFarmResearchEdit);

$("#farm-research-history")?.addEventListener("click", async (event) => {
  const edit = event.target.closest("[data-edit-farm-run]");
  const remove = event.target.closest("[data-delete-farm-run]");
  if (!edit && !remove) return;
  const runId = Number((edit || remove).dataset[edit ? "editFarmRun" : "deleteFarmRun"]);
  if (edit) {
    try {
      const response = await fetch("/api/farm-research/runs");
      const rows = await response.json();
      if (!response.ok) throw new Error(rows.detail || "Could not load saved sample.");
      const run = rows.find((entry) => entry.id === runId);
      if (!run) throw new Error("Saved farm sample no longer exists.");
      const form = $("#farm-research-form");
      const request = run.request;
      form.elements.activity_name.value = request.activity_name;
      form.elements.league.value = request.league;
      form.elements.runs_completed.value = request.runs_completed;
      form.elements.duration_minutes.value = request.duration_minutes ?? "";
      form.elements.entry_cost_per_run_divine.value = request.entry_cost_per_run_divine;
      form.elements.additional_cost_total_divine.value = request.additional_cost_total_divine;
      const rewardRows = $("#farm-reward-rows");
      rewardRows.innerHTML = "";
      request.rewards.forEach((reward) => {
        addFarmRewardRow();
        const row = rewardRows.lastElementChild;
        row.querySelector('[name="reward_name"]').value = reward.name;
        row.querySelector('[name="reward_quantity"]').value = reward.quantity;
        row.querySelector('[name="reward_unit_value"]').value = reward.unit_value_divine ?? "";
        row.querySelector('[name="reward_value_basis"]').value = reward.value_basis;
      });
      editingFarmRunId = run.id;
      $("#farm-save-sample").textContent = "Update saved sample";
      $("#farm-cancel-edit").hidden = false;
      $("#farm-research-feedback").textContent = "Editing saved sample #" + run.id + ".";
      form.scrollIntoView({behavior: "smooth", block: "start"});
    } catch (error) {
      $("#farm-research-feedback").textContent = String(error.message || "Could not edit sample.");
    }
    return;
  }
  if (!window.confirm("Delete this saved farm sample? This cannot be undone.")) return;
  try {
    const response = await fetch("/api/farm-research/runs/" + runId, {method: "DELETE"});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not delete saved sample.");
    if (editingFarmRunId === runId) cancelFarmResearchEdit();
    $("#farm-research-feedback").textContent = "Saved farm sample deleted.";
    await loadFarmResearchHistory();
  } catch (error) {
    $("#farm-research-feedback").textContent = String(error.message || "Could not delete sample.");
  }
});

loadFarmResearchHistory();
