/**
 * Kubernetes SRE Copilot - Settings & System View Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  function loadSettings() {
    var container = document.getElementById("panel-settings-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var apiBase = window.RAG_API_BASE || "(same-origin / default)";
    var currentTheme = document.documentElement.getAttribute("data-theme") || "light";

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Settings & System</h1>
          <p class="view-subtitle">Console preferences, active API endpoints, and simulated demo state.</p>
        </div>
      </div>

      <div class="dashboard-split">
        <div class="surface-card">
          <div class="surface-card-header">
            <div class="card-title">Console Theme</div>
          </div>
          <div style="font-size: 14px; margin: 12px 0;">
            <p>Select your preferred visual theme for the operations console:</p>
            <div style="display: flex; gap: 16px; margin-top: 14px;">
              <label class="usa-radio">
                <input class="usa-radio__input" type="radio" name="theme-radio" value="light" ${currentTheme === 'light' ? 'checked' : ''} />
                <span class="usa-radio__label">☀️ Editorial Light (Default)</span>
              </label>
              <label class="usa-radio">
                <input class="usa-radio__input" type="radio" name="theme-radio" value="dark" ${currentTheme === 'dark' ? 'checked' : ''} />
                <span class="usa-radio__label">🌙 Industrial Dark</span>
              </label>
            </div>
          </div>
        </div>

        <div class="surface-card">
          <div class="surface-card-header">
            <div class="card-title">API Connection Status</div>
          </div>
          <div style="font-size: 14px; margin: 12px 0;">
            <table class="usa-table" style="font-size: 13px;">
              <tr><td><strong>Configured API Base:</strong></td><td class="font-mono">${esc(apiBase)}</td></tr>
              <tr><td><strong>Execution Mode:</strong></td><td>${isDemo ? '<span class="usa-tag usa-tag--warning">DEMO MODE (Isolated)</span>' : '<span class="usa-tag usa-tag--success">LIVE BACKEND</span>'}</td></tr>
              <tr><td><strong>Browser Origin:</strong></td><td class="font-mono">${esc(window.location.origin)}</td></tr>
            </table>
          </div>
        </div>
      </div>

      <div class="surface-card" style="margin-top: 20px;">
        <div class="surface-card-header">
          <div class="card-title">Demo Mode Switches & Simulations</div>
        </div>
        <div style="font-size: 14px; margin: 12px 0;">
          <p>
            Demo mode intercepts all <code>window.fetch</code> calls and returns verified schema fixtures.
            Test resilience against simulated failures by opening the URLs below:
          </p>
          <ul style="line-height: 1.8; font-family: var(--mono); font-size: 13px;">
            <li><a href="?demo=1">?demo=1</a> — Standard demo mode with all mock data and healthy clusters</li>
            <li><a href="?demo=1&sim=k8s-down">?demo=1&sim=k8s-down</a> — Simulates Kubernetes control plane timeout (HTTP 500)</li>
            <li><a href="?demo=1&sim=db-down">?demo=1&sim=db-down</a> — Simulates PostgreSQL incident/history database outage (HTTP 500)</li>
            <li><a href="?demo=1&sim=offline">?demo=1&sim=offline</a> — Simulates total network offline (fetch reject)</li>
          </ul>
        </div>
      </div>
    `;

    document.querySelectorAll('input[name="theme-radio"]').forEach(function (radio) {
      radio.addEventListener("change", function () {
        setTheme(radio.value);
      });
    });
  }

  function setTheme(theme) {
    if (theme === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
    try {
      localStorage.setItem("rag_theme", theme);
    } catch (e) {}
  }

  function initTheme() {
    try {
      var saved = localStorage.getItem("rag_theme");
      if (saved === "dark") {
        document.documentElement.setAttribute("data-theme", "dark");
      }
    } catch (e) {}
  }

  global.SettingsView = {
    load: loadSettings,
    initTheme: initTheme,
    setTheme: setTheme
  };
})(window);

