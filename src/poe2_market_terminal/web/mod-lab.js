const modEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const modLines = (value) => value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
const divine = (value) => value == null ? "—" : `${Number(value).toLocaleString(undefined,{maximumFractionDigits:2})} DIV`;
const nativePrice = (value, currency) => `${Number(value).toLocaleString(undefined,{maximumFractionDigits:2})} ${modEscape(currency)}`;

async function loadModValuations() {
  const target = document.querySelector("#mod-valuation-rows");
  if (!target) return;
  try {
    const response = await fetch("/api/mods/valuations?limit=1000");
    if (!response.ok) throw new Error("Could not load mod valuations.");
    const rows = await response.json();
    const samples = rows.reduce((total, row) => total + row.sample_count, 0);
    document.querySelector("#mod-observation-count").textContent = `${samples} observations · ${rows.length} exact combinations`;
    target.innerHTML = rows.length ? rows.map((row) => {
      const mods = row.mods.length ? row.mods.map((mod) => `<span>${modEscape(mod)}</span>`).join("") : '<span>Base only</span>';
      const range = row.min_divine == null
        ? `${nativePrice(row.min_price, row.price_currency)} – ${nativePrice(row.max_price, row.price_currency)}`
        : `${divine(row.min_divine)} – ${divine(row.max_divine)}`;
      const medianValue = row.median_divine == null
        ? nativePrice(row.median_price, row.price_currency)
        : divine(row.median_divine);
      const premium = row.premium_vs_base_divine == null ? '<span class="value-muted">—</span>' : `<span class="premium-positive">+${divine(row.premium_vs_base_divine)}</span>`;
      const queueButton = ["tablet", "waystone"].includes(row.item_family)
        ? `<button class="button button-secondary queue-combo-button" type="button" data-queue-payload="${modEscape(JSON.stringify({item_family:row.item_family,item_base:row.item_base,tier:row.tier,mods:row.mods,league:row.league,priority:row.sample_count < 3 ? 80 : 50,reason:"mod_combo_review"}))}">Queue</button>`
        : "—";
      return `<tr><td>${modEscape(row.item_base)}<small class="table-subline">${modEscape(row.item_family || "equipment")} · Tier ${row.tier ?? "—"}</small></td><td><div class="mod-combo">${mods}</div></td><td class="value-cell">${medianValue}</td><td>${range}</td><td>${row.sample_count} <span class="value-muted">(${row.priced_sample_count} DIV-normalized)</span></td><td>${premium}</td><td>${modEscape(row.league)}<br><span class="value-muted">${modEscape(row.latest_source)} · ${new Date(row.latest_observed_at).toLocaleDateString()}</span></td><td>${queueButton}</td></tr>`;
    }).join("") : '<tr><td colspan="8" class="table-empty">No mod-combination observations yet. Add a real item price above to start building your database.</td></tr>';
  } catch (error) {
    target.innerHTML = '<tr><td colspan="7" class="table-empty">Could not load mod valuations. Check the local API.</td></tr>';
  }
}

async function submitModObservation(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const feedback = document.querySelector("#mod-form-feedback");
  const payload = {
    item_base: data.get("item_base").trim(),
    item_name: data.get("item_name").trim() || null,
    league: data.get("league").trim(),
    source: data.get("source").trim(),
    mods: modLines(data.get("mods")),
    price_amount: Number(data.get("price_amount")),
    price_currency: data.get("price_currency").trim(),
    price_kind: data.get("price_kind"),
  };
  if (data.get("divine_value")) payload.divine_value = Number(data.get("divine_value"));
  feedback.textContent = "Saving observation…";
  try {
    const response = await fetch("/api/mods/observations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail?.[0]?.msg || result.detail || "Could not save observation.");
    feedback.textContent = result.normalized_divine == null ? "Saved. No Divine conversion available for this price." : `Saved · normalized value ${divine(result.normalized_divine)}`;
    form.reset();
    form.elements.league.value = "Standard";
    form.elements.source.value = "Manual observation";
    form.elements.price_currency.value = "Divine";
    await loadModValuations();
  } catch (error) {
    feedback.textContent = error.message;
  }
}

async function submitModRegex(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const payload = { item_base: data.get("item_base").trim() || null, mods: modLines(data.get("mods")), max_length: 250 };
  const resultNode = document.querySelector("#regex-result");
  try {
    const response = await fetch("/api/mods/regex", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail?.[0]?.msg || result.detail || "Could not generate regex.");
    const status = result.fits ? "Fits the 250-character game limit" : "Too long for the 250-character game limit";
    resultNode.innerHTML = `<div class="regex-output" id="regex-output">${modEscape(result.pattern)}</div><div class="regex-meta ${result.fits ? "" : "over-limit"}"><span>${status} · ${result.length}/${result.max_length}</span><button class="copy-regex" id="copy-regex" type="button" ${result.fits ? "" : "disabled"}>Copy regex</button></div>`;
    document.querySelector("#copy-regex")?.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(result.pattern); document.querySelector("#copy-regex").textContent = "Copied ✓"; }
      catch { document.querySelector("#copy-regex").textContent = "Select text to copy"; }
    });
  } catch (error) {
    resultNode.textContent = error.message;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelector("#mod-observation-form")?.addEventListener("submit", submitModObservation);
  document.querySelector("#mod-regex-form")?.addEventListener("submit", submitModRegex);
  document.querySelector('[data-view="mods"]')?.addEventListener("click", loadModValuations);
  loadModValuations();
});
