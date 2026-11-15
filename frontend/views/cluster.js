/**
 * Kubernetes SRE Query - Cluster, Pods, Deployments, Events & Logs Controllers
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  var API_BASE = window.RAG_API_BASE || "";

  // -------------------------------------------------------- Cluster Explorer
  async function loadCluster() {
    var container = document.getElementById("panel-cluster-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    try {
      var [podsRes, deploysRes] = await Promise.all([
        fetch(API_BASE + "/k8s/pods"),
        fetch(API_BASE + "/k8s/deployments")
      ]);

      if (!podsRes.ok || !deploysRes.ok) {
        throw new Error("Cluster API responded with " + podsRes.status);
      }

      var pods = await podsRes.json();
      var deploys = await deploysRes.json();

      var nsMap = {};
      pods.forEach(function (pod) {
        var ns = (pod.metadata && pod.metadata.namespace) || "default";
        if (!nsMap[ns]) nsMap[ns] = { pods: [], deploys: [] };
        nsMap[ns].pods.push(pod);
      });

      deploys.forEach(function (dep) {
        var ns = (dep.metadata && dep.metadata.namespace) || "default";
        if (!nsMap[ns]) nsMap[ns] = { pods: [], deploys: [] };
        nsMap[ns].deploys.push(dep);
      });

      var nsCards = Object.keys(nsMap).sort().map(function (ns) {
        var data = nsMap[ns];
        var runningCount = data.pods.filter(function (p) {
          return p.status && p.status.phase === "Running";
        }).length;

        return `
          <div class="surface-card">
            <div class="surface-card-header">
              <div class="card-title font-mono">${esc(ns)}</div>
              <span class="usa-tag usa-tag--info">${data.pods.length} pods</span>
            </div>
            <div style="font-size: 14px; margin: 12px 0;">
              <div><strong>Deployments:</strong> ${data.deploys.length}</div>
              <div><strong>Healthy Pods:</strong> ${runningCount} / ${data.pods.length}</div>
            </div>
            <div style="display: flex; gap: 8px; margin-top: 14px;">
              <button class="usa-button usa-button--outline btn-sm" onclick="ClusterView.filterByNamespace('${esc(ns)}')">
                View Pods in ${esc(ns)} ›
              </button>
            </div>
          </div>
        `;
      }).join("");

      container.innerHTML = `
        <div class="view-header">
          <div>
            <h1 class="view-title">Cluster Explorer ${demoBadge}</h1>
            <p class="view-subtitle">Namespace topologies derived from pods and deployments.</p>
          </div>
        </div>
        <div class="derived-banner">
          <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-info"></use></svg>
          <span>Namespace metrics derived from pods and deployments (no dedicated namespace route).</span>
        </div>
        <div class="metrics-grid" style="margin-top: 20px;">
          ${nsCards || '<p class="empty-text">No active namespaces found.</p>'}
        </div>
      `;
    } catch (err) {
      container.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Cluster Telemetry Error</p>
          <p>${esc(err.message)}</p>
          <p class="muted">Check cluster connectivity or verify backend /k8s endpoints.</p>
        </div>
      `;
    }
  }

  // ------------------------------------------------------- Pods & Workloads
  var currentPodFilterNs = "";

  async function loadPods() {
    var container = document.getElementById("panel-pods-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Pods & Workloads ${demoBadge}</h1>
          <p class="view-subtitle">Live container status, restart metrics, and crash diagnostic inspection.</p>
        </div>
        <div class="header-controls">
          <select id="pod-ns-filter" class="usa-select" style="min-width: 180px;">
            <option value="">All Namespaces</option>
          </select>
          <input type="text" id="pod-search" class="usa-input" placeholder="Search pods..." style="max-width: 240px;" />
          <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-pods">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
            Refresh
          </button>
        </div>
      </div>
      <div id="pods-table-container" class="table-wrap">
        <div class="loading-state"><span class="spinner"></span> Loading pods...</div>
      </div>
      <div id="pod-drawer" class="drawer hidden">
        <div class="drawer-header">
          <h3 id="drawer-pod-title" class="font-mono">Pod Details</h3>
          <button class="drawer-close" id="btn-close-pod-drawer">&times;</button>
        </div>
        <div id="drawer-pod-body" class="drawer-body"></div>
      </div>
    `;

    document.getElementById("btn-refresh-pods").addEventListener("click", fetchAndRenderPods);
    document.getElementById("btn-close-pod-drawer").addEventListener("click", function () {
      document.getElementById("pod-drawer").classList.add("hidden");
    });
    document.getElementById("pod-search").addEventListener("input", filterPodRows);

    await fetchAndRenderPods();
  }

  var cachedPodsData = [];

  async function fetchAndRenderPods() {
    var tableWrap = document.getElementById("pods-table-container");
    if (!tableWrap) return;

    try {
      var query = currentPodFilterNs ? "?namespace=" + encodeURIComponent(currentPodFilterNs) : "";
      var res = await fetch(API_BASE + "/k8s/pods" + query);
      if (!res.ok) throw new Error("Failed to load pods: " + res.status);

      cachedPodsData = await res.json();
      populatePodNamespaceFilter(cachedPodsData);
      renderPodsTable(cachedPodsData);
    } catch (err) {
      tableWrap.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Pods Telemetry Unavailable</p>
          <p>${esc(err.message)}</p>
        </div>
      `;
    }
  }

  function populatePodNamespaceFilter(pods) {
    var filterEl = document.getElementById("pod-ns-filter");
    if (!filterEl) return;
    var current = filterEl.value;
    var namespaces = new Set();
    pods.forEach(function (p) {
      if (p.metadata && p.metadata.namespace) namespaces.add(p.metadata.namespace);
    });

    filterEl.innerHTML = '<option value="">All Namespaces</option>' +
      Array.from(namespaces).sort().map(function (ns) {
        return `<option value="${esc(ns)}"${ns === currentPodFilterNs ? ' selected' : ''}>${esc(ns)}</option>`;
      }).join("");

    filterEl.onchange = function () {
      currentPodFilterNs = filterEl.value;
      fetchAndRenderPods();
    };
  }

  function getPodEffectiveStatus(pod) {
    var phase = (pod.status && pod.status.phase) || "Unknown";
    var cStatuses = (pod.status && pod.status.containerStatuses) || [];

    for (var i = 0; i < cStatuses.length; i++) {
      var cs = cStatuses[i];
      if (cs.state && cs.state.waiting && cs.state.waiting.reason) {
        return { label: cs.state.waiting.reason, type: "critical" };
      }
      if (cs.state && cs.state.terminated && cs.state.terminated.reason) {
        return { label: cs.state.terminated.reason, type: "critical" };
      }
    }

    if (phase === "Running") return { label: "Running", type: "healthy" };
    if (phase === "Failed") return { label: "Failed", type: "critical" };
    if (phase === "Pending") return { label: "Pending", type: "warning" };
    return { label: phase, type: "unknown" };
  }

  function renderPodsTable(pods) {
    var tableWrap = document.getElementById("pods-table-container");
    if (!tableWrap) return;

    if (!Array.isArray(pods) || pods.length === 0) {
      tableWrap.innerHTML = '<p class="empty-text">No pods found in selected namespace.</p>';
      return;
    }

    var rows = pods.map(function (pod, idx) {
      var name = pod.metadata ? pod.metadata.name : "unnamed";
      var ns = pod.metadata ? pod.metadata.namespace : "default";
      var node = (pod.spec && pod.spec.nodeName) || "—";
      var statusObj = getPodEffectiveStatus(pod);

      var cStatuses = (pod.status && pod.status.containerStatuses) || [];
      var readyCount = cStatuses.filter(function (cs) { return cs.ready; }).length;
      var readyRatio = `${readyCount}/${cStatuses.length || 1}`;

      var totalRestarts = cStatuses.reduce(function (sum, cs) {
        return sum + (cs.restartCount || 0);
      }, 0);

      var age = pod.metadata && pod.metadata.creationTimestamp
        ? formatAge(new Date(pod.metadata.creationTimestamp))
        : "—";

      var lastTerm = "";
      cStatuses.forEach(function (cs) {
        if (cs.lastState && cs.lastState.terminated) {
          lastTerm = `Code ${cs.lastState.terminated.exitCode} (${cs.lastState.terminated.reason || 'Terminated'})`;
        }
      });

      return `
        <tr class="pod-table-row" data-index="${idx}" onclick="ClusterView.showPodDetail(${idx})">
          <td class="font-mono font-bold">${esc(name)}</td>
          <td class="font-mono">${esc(ns)}</td>
          <td>
            <span class="status-indicator status-${statusObj.type}">${esc(statusObj.label)}</span>
            ${lastTerm ? `<small class="text-critical font-mono" style="display:block;">${esc(lastTerm)}</small>` : ''}
          </td>
          <td class="font-mono">${readyRatio}</td>
          <td class="font-mono ${totalRestarts > 0 ? 'text-warning font-bold' : ''}">${totalRestarts}</td>
          <td class="font-mono">${esc(node)}</td>
          <td class="font-mono">${age}</td>
          <td>
            <button class="link-btn" onclick="event.stopPropagation(); ClusterView.showLogsForPod('${esc(ns)}', '${esc(name)}')">Logs ›</button>
          </td>
        </tr>
      `;
    }).join("");

    tableWrap.innerHTML = `
      <table class="usa-table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Namespace</th>
            <th>Effective Status</th>
            <th>Ready</th>
            <th>Restarts</th>
            <th>Node</th>
            <th>Age</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody id="pod-tbody">${rows}</tbody>
      </table>
    `;
  }

  function filterPodRows() {
    var query = (document.getElementById("pod-search").value || "").toLowerCase();
    var tbody = document.getElementById("pod-tbody");
    if (!tbody) return;
    Array.from(tbody.querySelectorAll("tr")).forEach(function (tr) {
      var text = tr.innerText.toLowerCase();
      tr.style.display = text.includes(query) ? "" : "none";
    });
  }

  function formatAge(date) {
    var diffMs = Date.now() - date.getTime();
    var mins = Math.floor(diffMs / 60000);
    if (mins < 60) return mins + "m";
    var hours = Math.floor(mins / 60);
    if (hours < 24) return hours + "h";
    return Math.floor(hours / 24) + "d";
  }

  function showPodDetail(index) {
    var pod = cachedPodsData[index];
    if (!pod) return;

    var drawer = document.getElementById("pod-drawer");
    var title = document.getElementById("drawer-pod-title");
    var body = document.getElementById("drawer-pod-body");
    if (!drawer || !body) return;

    var name = pod.metadata ? pod.metadata.name : "Pod";
    var ns = pod.metadata ? pod.metadata.namespace : "default";
    title.textContent = `${name} (${ns})`;

    var statusObj = getPodEffectiveStatus(pod);
    var yamlDump = esc(JSON.stringify(pod, null, 2));

    body.innerHTML = `
      <div class="drawer-section">
        <div class="drawer-label">Effective Status</div>
        <div class="status-indicator status-${statusObj.type}" style="display: inline-block;">
          ${esc(statusObj.label)}
        </div>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Pod Attributes</div>
        <table class="usa-table" style="font-size: 13px;">
          <tr><td><strong>Node:</strong></td><td class="font-mono">${esc(pod.spec ? pod.spec.nodeName : '—')}</td></tr>
          <tr><td><strong>Phase:</strong></td><td class="font-mono">${esc(pod.status ? pod.status.phase : '—')}</td></tr>
          <tr><td><strong>Created:</strong></td><td class="font-mono">${esc(pod.metadata ? pod.metadata.creationTimestamp : '—')}</td></tr>
        </table>
      </div>
      <div class="drawer-section">
        <button class="usa-button usa-button--outline btn-sm" onclick="ClusterView.showLogsForPod('${esc(ns)}', '${esc(name)}')">
          <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-file-text"></use></svg>
          Open Log Stream
        </button>
      </div>
      <div class="drawer-section">
        <div class="drawer-label">Raw Object Definition</div>
        <pre class="code-block font-mono" style="max-height: 300px; overflow-y: auto;"><code>${yamlDump}</code></pre>
      </div>
    `;

    drawer.classList.remove("hidden");
  }

  // ----------------------------------------------------------- Deployments
  async function loadDeployments() {
    var container = document.getElementById("panel-deployments-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    try {
      var res = await fetch(API_BASE + "/k8s/deployments");
      if (!res.ok) throw new Error("Deployments API error: " + res.status);
      var deploys = await res.json();

      var rows = deploys.map(function (d) {
        var name = d.metadata ? d.metadata.name : "unnamed";
        var ns = d.metadata ? d.metadata.namespace : "default";
        var desired = (d.spec && d.spec.replicas) || 0;
        var ready = (d.status && d.status.readyReplicas) || 0;
        var available = (d.status && d.status.availableReplicas) || 0;
        var updated = (d.status && d.status.updatedReplicas) || 0;

        var isHealthy = ready >= desired && desired > 0;
        var conditions = (d.status && d.status.conditions) || [];
        var condSummary = conditions.map(function (c) {
          return `${c.type}: ${c.status}`;
        }).join(" · ");

        return `
          <tr>
            <td class="font-mono font-bold">${esc(name)}</td>
            <td class="font-mono">${esc(ns)}</td>
            <td>
              <span class="status-indicator status-${isHealthy ? 'healthy' : 'warning'}">
                ${isHealthy ? 'Healthy' : 'Degraded'}
              </span>
            </td>
            <td class="font-mono">${ready} / ${desired}</td>
            <td class="font-mono">${available}</td>
            <td class="font-mono">${updated}</td>
            <td style="font-size: 13px;">${esc(condSummary || '—')}</td>
          </tr>
        `;
      }).join("");

      container.innerHTML = `
        <div class="view-header">
          <div>
            <h1 class="view-title">Deployments ${demoBadge}</h1>
            <p class="view-subtitle">Workload rollout states, replica convergence, and progression conditions.</p>
          </div>
        </div>
        <div class="table-wrap">
          <table class="usa-table">
            <thead>
              <tr>
                <th>Deployment</th>
                <th>Namespace</th>
                <th>Status</th>
                <th>Ready / Desired</th>
                <th>Available</th>
                <th>Updated</th>
                <th>Conditions</th>
              </tr>
            </thead>
            <tbody>${rows || '<tr><td colspan="7">No deployments found.</td></tr>'}</tbody>
          </table>
        </div>
      `;
    } catch (err) {
      container.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Deployments Telemetry Error</p>
          <p>${esc(err.message)}</p>
        </div>
      `;
    }
  }

  // --------------------------------------------------------- Events & Logs
  async function loadEvents() {
    var container = document.getElementById("panel-events-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Events & Logs Explorer ${demoBadge}</h1>
          <p class="view-subtitle">Raw cluster events stream and dedicated terminal log inspector.</p>
        </div>
      </div>

      <div class="dashboard-split" style="margin-bottom: 24px;">
        <!-- Events Stream -->
        <div class="surface-card" style="flex: 1;">
          <div class="surface-card-header">
            <div class="card-title">Cluster Events Stream</div>
            <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-events">Refresh Events</button>
          </div>
          <div id="events-table-wrap" class="table-wrap" style="max-height: 480px;">
            <div class="loading-state"><span class="spinner"></span> Loading events...</div>
          </div>
        </div>

        <!-- Terminal Log Viewer -->
        <div class="surface-card" style="flex: 1.2;">
          <div class="surface-card-header">
            <div class="card-title font-mono" id="log-viewer-title">Pod Log Viewer</div>
            <div style="display: flex; gap: 8px;">
              <select id="log-tail-select" class="usa-select" style="font-size: 13px; padding: 4px;">
                <option value="50">Tail 50</option>
                <option value="100" selected>Tail 100</option>
                <option value="250">Tail 250</option>
              </select>
              <button class="usa-button usa-button--outline btn-sm" id="btn-copy-logs">Copy</button>
            </div>
          </div>
          <div class="log-controls-bar">
            <input type="text" id="log-filter-input" class="usa-input" placeholder="Filter log text (e.g. ERROR, 137)..." style="font-size: 13px; padding: 4px 8px;" />
            <label style="font-size: 12px; display: flex; align-items: center; gap: 4px;">
              <input type="checkbox" id="log-wrap-toggle" /> Wrap lines
            </label>
          </div>
          <pre id="log-terminal-output" class="log-terminal">Select a pod from Pods & Workloads or click 'Logs ›' on an event to load output.</pre>
        </div>
      </div>
    `;

    document.getElementById("btn-refresh-events").addEventListener("click", fetchEvents);
    document.getElementById("btn-copy-logs").addEventListener("click", copyCurrentLogs);
    document.getElementById("log-filter-input").addEventListener("input", filterLogTerminal);
    document.getElementById("log-wrap-toggle").addEventListener("change", function (e) {
      var term = document.getElementById("log-terminal-output");
      if (term) term.classList.toggle("wrap-lines", e.target.checked);
    });
    document.getElementById("log-tail-select").addEventListener("change", function () {
      if (currentActiveLogPod) {
        showLogsForPod(currentActiveLogPod.ns, currentActiveLogPod.pod);
      }
    });

    await fetchEvents();
  }

  async function fetchEvents() {
    var wrap = document.getElementById("events-table-wrap");
    if (!wrap) return;

    try {
      var res = await fetch(API_BASE + "/k8s/events");
      if (!res.ok) throw new Error("Events API error: " + res.status);
      var events = await res.json();

      if (!Array.isArray(events) || events.length === 0) {
        wrap.innerHTML = '<p class="empty-text">No events recorded.</p>';
        return;
      }

      var rows = events.map(function (ev) {
        var isWarn = ev.type === "Warning";
        var inv = ev.involvedObject || {};
        var time = ev.lastTimestamp || (ev.metadata && ev.metadata.creationTimestamp) || "";
        var age = time ? formatAge(new Date(time)) : "—";

        return `
          <tr class="${isWarn ? 'row-warning' : ''}">
            <td><span class="usa-tag ${isWarn ? 'usa-tag--warning' : 'usa-tag--info'}">${esc(ev.reason || ev.type)}</span></td>
            <td class="font-mono">${esc(inv.kind || 'Object')}/${esc(inv.name || '—')}</td>
            <td class="font-mono">${esc(ev.metadata ? ev.metadata.namespace : 'default')}</td>
            <td>${esc(ev.message)}</td>
            <td class="font-mono">${age}</td>
            <td>
              ${
                inv.kind === "Pod"
                  ? `<button class="link-btn" onclick="ClusterView.showLogsForPod('${esc(ev.metadata ? ev.metadata.namespace : 'default')}', '${esc(inv.name)}')">Logs ›</button>`
                  : '—'
              }
            </td>
          </tr>
        `;
      }).join("");

      wrap.innerHTML = `
        <table class="usa-table" style="font-size: 13.5px;">
          <thead>
            <tr>
              <th>Reason</th>
              <th>Object</th>
              <th>Namespace</th>
              <th>Message</th>
              <th>Age</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    } catch (err) {
      wrap.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Events Telemetry Error</p>
          <p>${esc(err.message)}</p>
        </div>
      `;
    }
  }

  var currentActiveLogPod = null;
  var rawActiveLogText = "";

  async function showLogsForPod(ns, podName) {
    Router.navigateTo("events");
    currentActiveLogPod = { ns: ns, pod: podName };

    var title = document.getElementById("log-viewer-title");
    var term = document.getElementById("log-terminal-output");
    var tailSelect = document.getElementById("log-tail-select");
    var tail = tailSelect ? tailSelect.value : "100";

    if (title) title.textContent = `Logs: ${podName} (${ns})`;
    if (term) term.textContent = "Connecting to log stream...";

    try {
      var res = await fetch(API_BASE + `/k8s/pods/${encodeURIComponent(ns)}/${encodeURIComponent(podName)}/logs?tail=${tail}`);
      if (!res.ok) {
        var errBody = await res.json().catch(function () { return {}; });
        throw new Error(errBody.detail || "HTTP " + res.status);
      }
      var logData = await res.text();
      rawActiveLogText = logData;
      if (term) term.textContent = logData || "(Log output is empty)";
    } catch (err) {
      if (term) term.textContent = "Failed to stream logs: " + err.message;
    }
  }

  function filterLogTerminal() {
    var query = (document.getElementById("log-filter-input").value || "").toLowerCase();
    var term = document.getElementById("log-terminal-output");
    if (!term) return;

    if (!query) {
      term.textContent = rawActiveLogText;
      return;
    }

    var lines = rawActiveLogText.split("\n");
    var matched = lines.filter(function (l) {
      return l.toLowerCase().includes(query);
    });
    term.textContent = matched.join("\n") || "(No matching lines)";
  }

  function copyCurrentLogs() {
    if (!rawActiveLogText) return;
    navigator.clipboard.writeText(rawActiveLogText).then(function () {
      var btn = document.getElementById("btn-copy-logs");
      if (btn) {
        var orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(function () { btn.textContent = orig; }, 1500);
      }
    });
  }

  function filterByNamespace(ns) {
    currentPodFilterNs = ns;
    Router.navigateTo("pods");
  }

  global.ClusterView = {
    loadCluster: loadCluster,
    loadPods: loadPods,
    loadDeployments: loadDeployments,
    loadEvents: loadEvents,
    showPodDetail: showPodDetail,
    showLogsForPod: showLogsForPod,
    filterByNamespace: filterByNamespace
  };
})(window);

