from fastapi.testclient import TestClient

from poe2_market_terminal.main import app

client = TestClient(app)


def test_dashboard_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "Market explorer" in response.text
    assert "See the market." in response.text


def test_dashboard_assets_are_served():
    response = client.get("/assets/styles.css")
    assert response.status_code == 200
    assert ".app-shell" in response.text


def test_dashboard_api_health_is_available():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_settings_exposes_database_backup_and_restore_controls():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'href="/api/data/backup"' in dashboard.text
    assert 'id="database-restore-form"' in dashboard.text
    assert 'id="database-restore-feedback"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/data/restore"' in script.text


def test_crafting_workspace_exposes_exact_mod_market_context():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'name="target_mods"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "price_observations" in script.text
    assert "Observed market context" in script.text
    assert "target_mods:" in script.text
    assert "market_price_quote_currency" in script.text
    assert "market_price_age_hours" in script.text


def test_alert_watchlist_displays_last_observed_market_context():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "alert.last_observed" in script.text
    assert "Last seen:" in script.text
    assert "No matching listing or completed-trade observation stored." in script.text


def test_opportunity_cockpit_exposes_ranked_filters_and_manual_handoffs():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'data-view="opportunities"' in dashboard.text
    assert 'id="view-opportunities"' in dashboard.text
    assert 'id="opportunity-filter"' in dashboard.text
    assert "data-opportunity-price-check" in dashboard.text
    assert "Research signals, not guaranteed profit" in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "buildOpportunityFeed" in script.text
    assert "loadOpportunityCockpit" in script.text
    assert "data-opportunity-market" in script.text


def test_opportunity_workspace_exposes_manual_fee_aware_profit_calculator():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="profit-calculator-form"' in dashboard.text
    assert 'name="fee_pct"' in dashboard.text
    assert 'name="fixed_fee_sale_currency"' in dashboard.text
    assert 'name="sale_price_basis"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "/api/profit/calculate" in script.text
    assert "fee_assumptions_missing" in script.text or "net_profit_total_divine" in script.text


def test_saving_settings_refreshes_league_dependent_workspace_data():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    submit_start = source.index('$("#app-settings-form")?.addEventListener("submit"')
    submit_end = source.index('$("#first-run-form")?.addEventListener("submit"', submit_start)
    settings_submit = source[submit_start:submit_end]
    assert "state.settings = result;" in settings_submit
    assert "await refreshData();" in settings_submit


def test_shared_refresh_reloads_scanner_for_every_workspace_and_clears_stale_results():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    refresh_start = source.index("async function refreshData()")
    refresh_end = source.index("async function loadWorkerStatus()", refresh_start)
    refresh_flow = source[refresh_start:refresh_end]
    assert "await loadScanner();" in refresh_flow
    assert refresh_flow.index("await loadScanner();") < refresh_flow.index("renderData();")
    assert (
        'if (["scanner", "opportunities"].includes(state.activeView)) await loadScanner();'
        not in refresh_flow
    )
    loader_start = source.index("async function loadScanner()")
    loader_end = source.index("function renderMods()", loader_start)
    loader = source[loader_start:loader_end]
    assert "state.scannerError = null;" in loader
    assert "state.scanner = [];" in loader
    cockpit_start = source.index("function renderOpportunityCockpit()")
    cockpit_end = source.index("async function loadOpportunityCockpit()", cockpit_start)
    assert "state.scannerError" in source[cockpit_start:cockpit_end]


def test_market_refresh_reloads_evidence_driven_research_queue():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    refresh_start = source.index("async function refreshData()")
    refresh_end = source.index("async function loadWorkerStatus()", refresh_start)
    refresh_flow = source[refresh_start:refresh_end]
    assert "await loadResearchQueue();" in refresh_flow
    queue_start = source.index("async function loadResearchQueue()")
    queue_end = source.index("function renderSettings()", queue_start)
    queue_loader = source[queue_start:queue_end]
    assert 'fetch("/api/research-queue")' in queue_loader
    assert "state.researchQueue = await response.json();" in queue_loader
    assert "renderResearchQueue();" in queue_loader


def test_settings_expose_guided_pro_and_optional_league_start_guide():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'name="experience_mode"' in dashboard.text
    assert 'value="guided"' in dashboard.text
    assert 'value="pro"' in dashboard.text
    assert 'name="league_start_guide_enabled"' in dashboard.text
    assert "No AI, cloud processing or extra market requests" in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'experience_mode: String(data.get("experience_mode") || "guided")' in script.text
    assert (
        "league_start_guide_enabled: form.elements.league_start_guide_enabled.checked"
        in script.text
    )


def test_interface_preferences_and_data_source_labels_match_actual_capabilities():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="league-start-guide"' in dashboard.text
    assert 'id="league-guide-title"' in dashboard.text
    assert "Item-level completed sales" in dashboard.text
    assert "Aggregate currency-exchange trades are stored separately" in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "experiencePresentation(settings)" in script.text
    assert 'document.body.classList.toggle("experience-pro"' in script.text
    assert "leagueGuide.hidden = !presentation.leagueStartGuideEnabled" in script.text

    styles = client.get("/assets/styles.css")
    assert styles.status_code == 200
    assert ".league-start-guide[hidden]" in styles.text
    assert ".experience-pro .settings-help" in styles.text


def test_crafting_outcome_editor_supports_dynamic_two_to_ten_outcomes_and_saved_recipes():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="crafting-add-outcome"' in dashboard.text
    assert dashboard.text.count("data-remove-crafting-outcome") == 3

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "function addCraftingOutcome" in script.text
    assert "function resetCraftingOutcomeRows(outcomes)" in script.text
    assert "rows.length >= 10" in script.text
    assert 'const outcomes = [...form.querySelectorAll(".crafting-outcome-row")]' in script.text
    assert "resetCraftingOutcomeRows(request.outcomes || [])" in script.text


def test_farm_research_workspace_is_connected_to_sample_economics_api():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="farm-research-form"' in dashboard.text
    assert 'id="farm-reward-rows"' in dashboard.text
    assert 'id="farm-research-result"' in dashboard.text
    assert 'id="farm-research-history"' in dashboard.text
    assert 'id="farm-cancel-edit"' in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/farm-research/runs"' in script.text
    assert '"/api/farm-research/runs/" + editingFarmRunId' in script.text
    assert 'method: "DELETE"' in script.text
    assert "async function loadFarmResearchHistory()" in script.text
    assert "function addFarmRewardRow()" in script.text
    assert "No future drop probabilities were inferred" in script.text


def test_alert_audio_is_primed_on_the_first_user_gesture_for_later_background_alerts():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "function getAlertAudioContext()" in script.text
    assert (
        'document.addEventListener("pointerdown", primeAlertAudio, { once: true, passive: true })'
        in script.text
    )
    assert 'document.addEventListener("keydown", primeAlertAudio, { once: true })' in script.text
    assert "context.resume().catch(() => {})" in script.text
    assert "function playAlertSound()" in script.text


def test_alert_history_exposes_read_action_and_api_refresh():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'event.target.closest("[data-alert-read]")' in script.text
    assert '"/api/alerts/events/" + alertRead.dataset.alertRead + "/read"' in script.text
    assert "await reloadAlerts()" in script.text
    assert '"/api/alerts/events?limit=100"' in script.text


def test_alert_history_unread_badge_uses_unbounded_count_endpoint():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/alerts/events/unread-count")' in script.text
    assert "state.alertUnreadCount = Number(unreadCount.unread_count || 0)" in script.text
    assert "String(state.alertUnreadCount)" in script.text


def test_paper_risk_settings_form_is_connected_to_persisted_api():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    for field in (
        "preset",
        "reserve_mode",
        "reserve_value",
        "max_position_divine",
        "max_invested_divine",
        "max_loss_per_position_divine",
        "max_open_positions",
    ):
        assert f'name="{field}"' in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'riskForm?.addEventListener("submit"' in script.text
    assert 'fetch("/api/paper/risk-settings"' in script.text
    assert 'method: "PUT"' in script.text
    assert "await loadPaper()" in script.text
    assert "renderSettings()" in script.text
    assert "Risk limits saved." in script.text


def test_paper_trade_form_books_through_api_and_renders_loss_threshold_warning():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="paper-trade-form"' in dashboard.text
    for field in ("action", "item_name", "quantity", "unit_price", "price_currency"):
        assert f'name="{field}"' in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    assert '$("#paper-trade-form")?.addEventListener("submit"' in source
    assert 'fetch("/api/paper/trades"' in source
    assert 'method: "POST"' in source
    assert "state.paper = result.portfolio;" in source
    assert "renderPaper();" in source
    assert "const lossWarning = pnl != null && pnl < -lossLimit;" in source
    assert "No automatic sale." in source


def test_alert_notifications_follow_periodic_refresh_and_open_matching_history_event():
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    assert "window.setInterval(refreshData, 60000);" in source
    assert "await reloadAlerts();" in source
    assert (
        "for (const entry of events) if (!previousIds.has(entry.id)) notifyAlertHit(entry);"
        in source
    )
    assert "notification.onclick = () => {" in source
    assert 'setView("alerts");' in source
    assert 'document.querySelector(`[data-alert-event="${entry.id}"]`)' in source


def test_farm_research_exposes_repeated_sample_statistics_in_ui_and_api():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="farm-research-summary"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/farm-research/summary")' in script.text
    assert "confidence_interval_95" in script.text
    assert "not a forecast" in script.text
    summary = client.get("/api/farm-research/summary")
    assert summary.status_code == 200
    assert isinstance(summary.json(), list)


def test_paper_fx_ui_displays_source_basis_and_transaction_provenance():
    from pathlib import Path

    source = (Path(__file__).parents[1] / "src/poe2_market_terminal/web/app.js").read_text(
        encoding="utf-8"
    )
    assert "paper.fx_rate_evidence" in source
    assert "evidence.source" in source
    assert "evidence.price_kind" in source
    assert "t.fx_source" in source
    assert "t.fx_observed_at" in source


def test_retention_preview_api_is_read_only_and_validates_age():
    response = client.get("/api/data/retention", params={"older_than_days": 90})

    assert response.status_code == 200
    report = response.json()
    assert report["retention_days"] == 90
    assert report["deletion_performed"] is False
    assert report["policy"].startswith("Read-only preview")
    assert "market_observations" in report["tables"]
    assert "mod_combo_observations" in report["tables"]
    assert "paper_transactions" in report["tables"]

    invalid = client.get("/api/data/retention", params={"older_than_days": 0})
    assert invalid.status_code == 422


def test_settings_exposes_read_only_retention_preview_controls():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="retention-preview"' in dashboard.text
    assert 'id="retention-age"' in dashboard.text
    assert 'id="retention-refresh"' in dashboard.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert 'fetch("/api/data/retention?older_than_days="' in script.text
    assert "Read-only preview" in script.text
    assert "no deletion performed" in script.text


def test_settings_exposes_latest_market_sync_diagnostics_and_partial_failures():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'id="sync-diagnostics"' in dashboard.text
    assert 'id="sync-diagnostics-state"' in dashboard.text
    assert 'id="sync-diagnostics-summary"' in dashboard.text
    assert 'id="sync-diagnostics-categories"' in dashboard.text
    assert 'id="sync-diagnostics-errors"' in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    assert "function renderSyncDiagnostics(worker)" in source
    assert "result.category_errors || {}" in source
    assert "result.categories || {}" in source
    assert "market_observations_duplicate" in source
    assert "mod_combinations_duplicate" in source
    assert "result.partial" in source
    assert "renderSyncDiagnostics(worker);" in source


def test_historical_price_scenarios_are_loaded_and_rendered_in_market_regime():
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "Historical scenario ranges" in dashboard.text
    assert 'id="scenario-rows"' in dashboard.text
    assert 'id="scenario-method"' in dashboard.text

    script = client.get("/assets/app.js")
    assert script.status_code == 200
    source = script.text
    assert 'fetch("/api/market/price-scenarios")' in source
    assert "state.priceScenarios" in source
    assert "const scenarios = state.priceScenarios || {};" in source
    assert "Not enough fresh, comparable observations" in source
    assert "scenarios.method" in source
