/**
 * Kubernetes SRE Copilot - Cache & Performance View Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  var API_BASE = window.RAG_API_BASE || "";

  async function loadPerformance() {
    var container = document.getElementById("panel-performance-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Cache & Pipeline Performance ${demoBadge}</h1>
          <p class="view-subtitle">Monitor multi-tier caching hit rates, memory evictions, latency savings, and Redis shared layer.</p>
        </div>
        <div class="header-controls">
          <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-cache">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
            Refresh
          </button>
        </div>
      </div>

      <div id="perf-tier-grid" class="metrics-grid" style="margin-bottom: 24px;">
        <div class="loading-state"><span class="spinner"></span> Loading cache metrics...</div>
      </div>

      <div class="surface-card">
        <div class="surface-card-header">
          <div class="card-title">Cache Maintenance Operations</div>
        </div>
        <div style="font-size: 14px; margin: 10px 0;">
          <p>
            Clearing the cache invalidates exact and semantic answer entries across all running instances.
            Subsequent user requests will perform full vector searches and LLM generation.
          </p>
          <div style="display: flex; align-items: center; gap: 14px; margin-top: 14px;">
            <button id="btn-clear-perf-cache" class="usa-button usa-button--outline btn-sm text-critical" type="button">
              Clear All Cache Tiers
            </button>
            <span id="perf-clear-status" class="muted font-mono" style="font-size: 13px;"></span>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btn-refresh-cache").addEventListener("click", fetchCacheStats);
    document.getElementById("btn-clear-perf-cache").addEventListener("click", handleClearCache);

    await fetchCacheStats();
  }

  async function fetchCacheStats() {
    var grid = document.getElementById("perf-tier-grid");
    if (!grid) return;

    try {
      var res = await fetch(API_BASE + "/cache/stats");
      if (!res.ok) throw new Error("Cache stats HTTP " + res.status);
      var stats = await res.json();

      var tierCards = Object.keys(stats).map(function (tierKey) {
        var tier = stats[tierKey] || {};
        var name = tierKey.replace(/_/g, " ").toUpperCase();
        var hitRatePct = typeof tier.hit_rate === "number"
          ? (tier.hit_rate * 100).toFixed(1) + "%"
          : (tier.hits + tier.misses > 0 ? ((tier.hits / (tier.hits + tier.misses)) * 100).toFixed(1) + "%" : "0.0%");

        return `
          <div class="metric-card">
            <div class="metric-label">${esc(name)}</div>
            <div class="metric-value font-mono">${hitRatePct}</div>
            <div class="metric-meta font-mono" style="margin-top: 6px;">
              <div>Hits: <b>${tier.hits || 0}</b> · Misses: <b>${tier.misses || 0}</b></div>
              <div>Entries: <b>${tier.count || 0}</b> / ${tier.max_entries || '∞'}</div>
              <div>Backend: <span class="usa-tag">${esc(tier.backend || 'in-process')}</span></div>
            </div>
          </div>
        `;
      }).join("");

      grid.innerHTML = tierCards || '<p class="empty-text">No cache tiers configured.</p>';
    } catch (err) {
      grid.innerHTML = `<div class="usa-alert usa-alert--error"><p>${esc(err.message)}</p></div>`;
    }
  }

  async function handleClearCache() {
    if (!confirm("Are you sure you want to flush all cache tiers?")) return;
    var btn = document.getElementById("btn-clear-perf-cache");
    var status = document.getElementById("perf-clear-status");
    if (btn) btn.disabled = true;
    if (status) status.textContent = "Flushing cache...";

    try {
      var res = await fetch(API_BASE + "/cache/clear", { method: "POST" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      if (status) status.textContent = "All cache tiers successfully cleared.";
      await fetchCacheStats();
    } catch (err) {
      if (status) status.textContent = "Failed to clear cache: " + err.message;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  global.PerformanceView = {
    load: loadPerformance
  };
})(window);

