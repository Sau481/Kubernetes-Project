/**
 * Kubernetes SRE Query - Incident Management Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  var API_BASE = window.RAG_API_BASE || "";
  var cachedIncidents = [];

  async function loadIncidents() {
    var container = document.getElementById("panel-incidents-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Incident Management ${demoBadge}</h1>
          <p class="view-subtitle">Review cluster outages, postmortems, root cause analysis, and resolution tracking.</p>
        </div>
        <div class="header-controls">
          <select id="inc-filter-sev" class="usa-select" style="min-width: 140px;">
            <option value="">All Severities</option>
            <option value="sev1">SEV1 Critical</option>
            <option value="sev2">SEV2 High</option>
            <option value="sev3">SEV3 Medium</option>
          </select>
          <select id="inc-filter-status" class="usa-select" style="min-width: 140px;">
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="investigating">Investigating</option>
            <option value="resolved">Resolved</option>
          </select>
          <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-incidents">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
            Refresh
          </button>
        </div>
      </div>

      <div id="incidents-summary-cards" class="metrics-grid" style="margin-bottom: 24px;"></div>
      <div id="incidents-table-container" class="table-wrap">
        <div class="loading-state"><span class="spinner"></span> Loading incident records...</div>
      </div>

      <!-- Incident Detail Drawer -->
      <div id="incident-drawer" class="drawer hidden">
        <div class="drawer-header">
          <h3 id="drawer-incident-title">Incident Details</h3>
          <button class="drawer-close" id="btn-close-incident-drawer">&times;</button>
        </div>
        <div id="drawer-incident-body" class="drawer-body"></div>
      </div>
    `;

    document.getElementById("btn-refresh-incidents").addEventListener("click", fetchIncidents);
    document.getElementById("inc-filter-sev").addEventListener("change", fetchIncidents);
    document.getElementById("inc-filter-status").addEventListener("change", fetchIncidents);
    document.getElementById("btn-close-incident-drawer").addEventListener("click", function () {
      document.getElementById("incident-drawer").classList.add("hidden");
    });

    await fetchIncidents();
  }

  async function fetchIncidents() {
    var tableWrap = document.getElementById("incidents-table-container");
    var summaryCards = document.getElementById("incidents-summary-cards");
    if (!tableWrap) return;

    var sev = document.getElementById("inc-filter-sev").value;
    var status = document.getElementById("inc-filter-status").value;

    var params = new URLSearchParams();
    if (sev) params.set("severity", sev);
    if (status) params.set("status", status);
    params.set("limit", "50");

    try {
      var res = await fetch(API_BASE + "/incidents?" + params.toString());
      if (!res.ok) {
        var errBody = await res.json().catch(function () { return {}; });
        throw new Error(errBody.detail || "HTTP " + res.status);
      }

      cachedIncidents = await res.json();
      renderIncidentMetrics(cachedIncidents, summaryCards);
      renderIncidentTable(cachedIncidents, tableWrap);
    } catch (err) {
      tableWrap.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Incident store unavailable</p>
          <p>${esc(err.message)}</p>
          <p class="muted">PostgreSQL incident tracking database connection required.</p>
        </div>
      `;
      if (summaryCards) summaryCards.innerHTML = "";
    }
  }

  function renderIncidentMetrics(incidents, container) {
    if (!container) return;
    var total = incidents.length;
    var sev1Count = incidents.filter(function (i) { return i.severity === "sev1"; }).length;
    var activeCount = incidents.filter(function (i) {
      return i.resolution_status === "open" || i.resolution_status === "investigating";
    }).length;
    var impactingCount = incidents.filter(function (i) { return i.customer_impacting === 1; }).length;

    container.innerHTML = `
      <div class="metric-card">
        <div class="metric-label">Total Filtered</div>
        <div class="metric-value">${total}</div>
        <div class="metric-meta font-mono">Records matched</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Active Outages</div>
        <div class="metric-value ${activeCount > 0 ? 'text-warning' : ''}">${activeCount}</div>
        <div class="metric-meta font-mono">Open / Investigating</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Critical (SEV1)</div>
        <div class="metric-value ${sev1Count > 0 ? 'text-critical' : ''}">${sev1Count}</div>
        <div class="metric-meta font-mono">Severe cluster impact</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Customer Impacting</div>
        <div class="metric-value font-mono">${impactingCount}</div>
        <div class="metric-meta text-muted font-mono">External service degradation</div>
      </div>
    `;
  }

  function renderIncidentTable(incidents, container) {
    if (!incidents || incidents.length === 0) {
      container.innerHTML = '<p class="empty-text">No incidents found matching current filters.</p>';
      return;
    }

    var rows = incidents.map(function (inc, idx) {
      var sevTag = inc.severity === "sev1" ? "usa-tag--error" : inc.severity === "sev2" ? "usa-tag--warning" : "usa-tag--info";
      var sevLabel = inc.severity === "sev1" ? "SEV1 Critical" : inc.severity === "sev2" ? "SEV2 High" : "SEV3 Medium";

      return `
        <tr class="clickable-row" onclick="IncidentsView.showDetail(${idx})">
          <td class="font-mono font-bold">#${inc.id}</td>
          <td><span class="usa-tag ${sevTag}">${sevLabel}</span></td>
          <td class="font-mono font-bold">${esc(inc.service)}</td>
          <td>${esc(inc.title)}</td>
          <td>
            <span class="status-indicator status-${esc(inc.resolution_status)}">${esc(inc.resolution_status)}</span>
          </td>
          <td class="font-mono">${inc.duration_minutes ? inc.duration_minutes + 'm' : '—'}</td>
          <td class="font-mono">${new Date(inc.started_at).toLocaleDateString()}</td>
          <td>
            <button class="link-btn" onclick="event.stopPropagation(); IncidentsView.showDetail(${idx})">Details ›</button>
          </td>
        </tr>
      `;
    }).join("");

    container.innerHTML = `
      <table class="usa-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Severity</th>
            <th>Service</th>
            <th>Incident Title</th>
            <th>Status</th>
            <th>Duration</th>
            <th>Started</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  function showDetail(index) {
    var inc = cachedIncidents[index];
    if (!inc) return;

    var drawer = document.getElementById("incident-drawer");
    var title = document.getElementById("drawer-incident-title");
    var body = document.getElementById("drawer-incident-body");
    if (!drawer || !body) return;

    title.textContent = `Incident #${inc.id}: ${inc.service}`;

    var parsedResources = [];
    try {
      parsedResources = JSON.parse(inc.affected_resources || "[]");
    } catch (e) {
      parsedResources = [inc.affected_resources];
    }

    body.innerHTML = `
      <div class="drawer-section">
        <div class="drawer-label">Title</div>
        <div style="font-size: 16px; font-weight: 600;">${esc(inc.title)}</div>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Classification</div>
        <table class="usa-table" style="font-size: 13px;">
          <tr><td><strong>Severity:</strong></td><td>${esc(inc.severity.toUpperCase())}</td></tr>
          <tr><td><strong>Resolution Status:</strong></td><td><span class="status-indicator status-${esc(inc.resolution_status)}">${esc(inc.resolution_status)}</span></td></tr>
          <tr><td><strong>Root Cause Category:</strong></td><td class="font-mono">${esc(inc.root_cause_category)}</td></tr>
          <tr><td><strong>Customer Impacting:</strong></td><td>${inc.customer_impacting ? '<span class="text-critical font-bold">Yes (1)</span>' : 'No (0)'}</td></tr>
        </table>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Description</div>
        <p style="font-size: 14px; line-height: 1.5;">${esc(inc.description || 'No description provided.')}</p>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Affected Resources</div>
        <ul style="margin: 0; padding-left: 20px; font-family: var(--mono); font-size: 13px;">
          ${parsedResources.map(function (res) { return `<li>${esc(res)}</li>`; }).join('') || '<li>None</li>'}
        </ul>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Troubleshooting Actions Taken</div>
        <p style="font-size: 14px; background: var(--muted-bg); padding: 8px 12px; border-radius: 4px;">
          ${esc(inc.troubleshooting_actions || 'None recorded.')}
        </p>
      </div>
      <div class="drawer-section">
        <button class="usa-button usa-button--outline btn-sm" onclick="Router.navigateTo('ask'); setTimeout(function(){ document.getElementById('question').value = 'Tell me about incident #${inc.id} affecting ${esc(inc.service)}'; document.getElementById('question').focus(); }, 100);">
          <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-sparkles"></use></svg>
          Ask Query About This Incident
        </button>
      </div>
    `;

    drawer.classList.remove("hidden");
  }

  global.IncidentsView = {
    load: loadIncidents,
    showDetail: showDetail
  };
})(window);

