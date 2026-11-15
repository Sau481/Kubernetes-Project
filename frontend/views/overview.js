/**
 * Kubernetes SRE Query - Overview View Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  async function loadOverview() {
    var container = document.getElementById("panel-overview-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo
      ? '<span class="demo-tag" title="Simulated data in DEMO MODE">DEMO DATA</span>'
      : '';

    try {
      // Fetch telemetry and incidents in parallel
      var [summaryRes, deploymentsRes, podsRes, incidentsRes] = await Promise.allSettled([
        fetch((window.RAG_API_BASE || "") + "/k8s/summary"),
        fetch((window.RAG_API_BASE || "") + "/k8s/deployments"),
        fetch((window.RAG_API_BASE || "") + "/k8s/pods"),
        fetch((window.RAG_API_BASE || "") + "/incidents?limit=10")
      ]);

      var summary = summaryRes.status === "fulfilled" && summaryRes.value.ok ? await summaryRes.value.json() : null;
      var rawDeployments = deploymentsRes.status === "fulfilled" && deploymentsRes.value.ok ? await deploymentsRes.value.json() : null;
      var rawPods = podsRes.status === "fulfilled" && podsRes.value.ok ? await podsRes.value.json() : null;
      var incidents = incidentsRes.status === "fulfilled" && incidentsRes.value.ok ? await incidentsRes.value.json() : null;

      var totalPods = summary ? summary.total_pods : (rawPods ? rawPods.length : "N/A");
      var runningPods = 0;
      var failedPods = 0;
      var unhealthyPods = 0;
      var distinctNodes = new Set();
      var derivedNamespaces = new Set();

      if (rawPods && Array.isArray(rawPods)) {
        rawPods.forEach(function (pod) {
          var phase = pod.status ? pod.status.phase : "";
          if (phase === "Running") runningPods += 1;
          if (phase === "Failed") failedPods += 1;

          if (pod.metadata && pod.metadata.namespace) derivedNamespaces.add(pod.metadata.namespace);
          if (pod.spec && pod.spec.nodeName) distinctNodes.add(pod.spec.nodeName);

          var cStatuses = (pod.status && pod.status.containerStatuses) || [];
          var hasUnhealthy = cStatuses.some(function (cs) {
            var waitingReason = cs.state && cs.state.waiting && cs.state.waiting.reason;
            var termReason = cs.lastState && cs.lastState.terminated && cs.lastState.terminated.reason;
            return (
              waitingReason === "CrashLoopBackOff" ||
              waitingReason === "ImagePullBackOff" ||
              waitingReason === "ErrImagePull" ||
              termReason === "OOMKilled"
            );
          });
          if (hasUnhealthy) unhealthyPods += 1;
        });
      } else if (summary && summary.pods) {
        summary.pods.forEach(function (p) {
          if (p.phase === "Running") runningPods += 1;
          if (p.phase === "Failed") failedPods += 1;
          if (p.namespace) derivedNamespaces.add(p.namespace);
        });
      }

      var totalDeployments = rawDeployments ? rawDeployments.length : (summary ? summary.total_deployments : "N/A");
      var healthyDeployments = 0;
      if (rawDeployments && Array.isArray(rawDeployments)) {
        rawDeployments.forEach(function (d) {
          var desired = (d.spec && d.spec.replicas) || 0;
          var ready = (d.status && d.status.readyReplicas) || 0;
          if (desired > 0 && ready >= desired) healthyDeployments += 1;
          if (d.metadata && d.metadata.namespace) derivedNamespaces.add(d.metadata.namespace);
        });
      }

      var activeIncidents = "Incident store unavailable";
      var activeCount = 0;
      if (incidents && Array.isArray(incidents)) {
        var activeList = incidents.filter(function (inc) {
          return inc.resolution_status === "open" || inc.resolution_status === "investigating";
        });
        activeCount = activeList.length;
        activeIncidents = activeCount.toString();
      }

      var recentEvents = (summary && summary.recent_events) || [];

      container.innerHTML = `
        <div class="overview-header">
          <div>
            <h1 class="view-title">Kubernetes Operations ${demoBadge}</h1>
            <p class="view-subtitle">Monitor cluster health, investigate incidents and access operational intelligence.</p>
          </div>
          <div class="overview-actions">
            <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-overview" type="button">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
              Refresh
            </button>
            <button class="usa-button btn-sm" onclick="Router.navigateTo('ask')" type="button">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-sparkles"></use></svg>
              Ask Query
            </button>
          </div>
        </div>

        <!-- Metric Cards Grid -->
        <div class="metrics-grid">
          <div class="metric-card">
            <div class="metric-label">Total Pods</div>
            <div class="metric-value">${totalPods}</div>
            <div class="metric-meta text-success font-mono">${runningPods} running</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Failed Pods</div>
            <div class="metric-value ${failedPods > 0 ? 'text-critical' : ''}">${failedPods}</div>
            <div class="metric-meta text-warning font-mono">${unhealthyPods} unhealthy (derived from container state)</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Deployment Health</div>
            <div class="metric-value">${healthyDeployments} / ${totalDeployments}</div>
            <div class="metric-meta font-mono">Desired replicas available</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Active Incidents</div>
            <div class="metric-value ${activeCount > 0 ? 'text-warning' : ''}">${activeIncidents}</div>
            <div class="metric-meta font-mono">SEV1–SEV3 open or investigating</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Nodes Hosting Pods</div>
            <div class="metric-value font-mono">${distinctNodes.size > 0 ? distinctNodes.size : 'N/A'}</div>
            <div class="metric-meta text-muted font-mono">Derived from pod nodeName (no nodes endpoint)</div>
          </div>
        </div>

        <!-- Operational Summary Layout -->
        <div class="dashboard-split">
          <!-- Recent Events Column -->
          <div class="surface-card">
            <div class="surface-card-header">
              <div class="card-title">
                <svg class="icon" aria-hidden="true"><use href="#icon-activity"></use></svg>
                Recent Cluster Events ${demoBadge}
              </div>
              <button class="link-btn" onclick="Router.navigateTo('events')">View all events ›</button>
            </div>
            <div class="event-stream">
              ${
                recentEvents.length === 0
                  ? '<p class="empty-text">No recent cluster events recorded.</p>'
                  : recentEvents.slice(0, 5).map(function (ev) {
                      var isWarn = ev.type === "Warning";
                      return `
                        <div class="event-item ${isWarn ? 'is-warning' : ''}">
                          <div class="event-badge">
                            <span class="usa-tag ${isWarn ? 'usa-tag--warning' : 'usa-tag--info'}">${esc(ev.reason || ev.type)}</span>
                          </div>
                          <div class="event-body">
                            <div class="event-msg">${esc(ev.message)}</div>
                            <div class="event-meta font-mono">${esc(ev.namespace)} · ${new Date(ev.timestamp).toLocaleTimeString()}</div>
                          </div>
                        </div>
                      `;
                    }).join('')
              }
            </div>
          </div>

          <!-- Active Incidents Column -->
          <div class="surface-card">
            <div class="surface-card-header">
              <div class="card-title">
                <svg class="icon" aria-hidden="true"><use href="#icon-alert-triangle"></use></svg>
                Active Incidents ${demoBadge}
              </div>
              <button class="link-btn" onclick="Router.navigateTo('incidents')">Manage incidents ›</button>
            </div>
            <div class="incident-stream">
              ${
                !Array.isArray(incidents) || incidents.length === 0
                  ? '<p class="empty-text">Incident store unavailable or no active incidents.</p>'
                  : incidents.slice(0, 4).map(function (inc) {
                      var sevTag = inc.severity === "sev1" ? "usa-tag--error" : inc.severity === "sev2" ? "usa-tag--warning" : "usa-tag--info";
                      var sevLabel = inc.severity === "sev1" ? "SEV1 Critical" : inc.severity === "sev2" ? "SEV2 High" : "SEV3 Medium";
                      return `
                        <div class="incident-row">
                          <div class="incident-head">
                            <span class="usa-tag ${sevTag}">${sevLabel}</span>
                            <span class="incident-service font-mono">${esc(inc.service)}</span>
                            <span class="status-indicator status-${esc(inc.resolution_status)}">${esc(inc.resolution_status)}</span>
                          </div>
                          <div class="incident-title">${esc(inc.title)}</div>
                          <div class="incident-time font-mono">Started: ${new Date(inc.started_at).toLocaleString()}</div>
                        </div>
                      `;
                    }).join('')
              }
            </div>
          </div>
        </div>

        <!-- Quick Access Banner -->
        <div class="quick-nav-bar">
          <div class="quick-nav-title">Quick Operational Actions:</div>
          <div class="quick-nav-buttons">
            <button class="quick-action-btn" onclick="Router.navigateTo('pods')">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-server"></use></svg>
              Explore Pods
            </button>
            <button class="quick-action-btn" onclick="Router.navigateTo('events')">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-file-text"></use></svg>
              Live Pod Logs
            </button>
            <button class="quick-action-btn" onclick="Router.navigateTo('lab')">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-search"></use></svg>
              Retrieval Lab
            </button>
            <button class="quick-action-btn" onclick="Router.navigateTo('knowledge')">
              <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-book-open"></use></svg>
              Runbook Catalog
            </button>
          </div>
        </div>
      `;

      var refreshBtn = document.getElementById("btn-refresh-overview");
      if (refreshBtn) refreshBtn.addEventListener("click", loadOverview);
    } catch (err) {
      container.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Overview Telemetry Unavailable</p>
          <p>${esc(err.message)}</p>
        </div>
      `;
    }
  }

  global.OverviewView = {
    load: loadOverview
  };
})(window);

