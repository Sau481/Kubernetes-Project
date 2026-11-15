/**
 * Kubernetes SRE Query - Query History & Approval Audit View Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  var API_BASE = window.RAG_API_BASE || "";
  var activeSubTab = "queries";

  async function loadHistory() {
    var container = document.getElementById("panel-history-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Query History & Audit Log ${demoBadge}</h1>
          <p class="view-subtitle">Review historical SRE questions, operator feedback ratings, and Text2SQL human approvals.</p>
        </div>
        <div class="header-controls">
          <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-history">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
            Refresh
          </button>
        </div>
      </div>

      <div class="tabs" style="padding: 0; margin-bottom: 20px;">
        <button class="tab is-active" id="subtab-queries" type="button">Questions & Feedback</button>
        <button class="tab" id="subtab-audit" type="button">Approval Audit Log</button>
      </div>

      <div id="history-queries-panel">
        <div id="history-table-wrap" class="table-wrap">
          <div class="loading-state"><span class="spinner"></span> Loading query history...</div>
        </div>
      </div>

      <div id="history-audit-panel" class="hidden">
        <div id="audit-table-wrap" class="table-wrap">
          <div class="loading-state"><span class="spinner"></span> Loading approval audit log...</div>
        </div>
      </div>

      <!-- Feedback Modal -->
      <div id="feedback-modal" class="modal-backdrop hidden">
        <div class="modal-box">
          <div class="modal-header">
            <h3>Provide Query Feedback</h3>
            <button class="modal-close" id="btn-close-feedback">&times;</button>
          </div>
          <form id="feedback-form" class="modal-body">
            <input type="hidden" id="feedback-query-id" />
            <p style="font-size: 14px; margin-top: 0;">Rate the answer quality for this SRE query:</p>
            <div style="display: flex; gap: 12px; margin: 14px 0;">
              <label class="usa-radio">
                <input class="usa-radio__input" type="radio" name="fb-rating" value="helpful" checked />
                <span class="usa-radio__label">👍 Helpful / Accurate</span>
              </label>
              <label class="usa-radio">
                <input class="usa-radio__input" type="radio" name="fb-rating" value="unhelpful" />
                <span class="usa-radio__label">👎 Unhelpful / Inaccurate</span>
              </label>
            </div>
            <div style="margin: 14px 0;">
              <label class="usa-label" for="feedback-notes">
                <span>Notes (optional)</span>
                <textarea id="feedback-notes" class="usa-textarea" rows="2" placeholder="Explain what was accurate or missing..."></textarea>
              </label>
            </div>
            <p id="feedback-modal-status" class="note text-critical"></p>
            <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px;">
              <button type="button" class="usa-button usa-button--outline btn-sm" id="btn-cancel-feedback">Cancel</button>
              <button type="submit" class="usa-button btn-sm">Submit Feedback</button>
            </div>
          </form>
        </div>
      </div>
    `;

    document.getElementById("btn-refresh-history").addEventListener("click", refreshCurrentSubTab);
    document.getElementById("subtab-queries").addEventListener("click", function () { switchSubTab("queries"); });
    document.getElementById("subtab-audit").addEventListener("click", function () { switchSubTab("audit"); });
    document.getElementById("btn-close-feedback").addEventListener("click", closeFeedbackModal);
    document.getElementById("btn-cancel-feedback").addEventListener("click", closeFeedbackModal);
    document.getElementById("feedback-form").addEventListener("submit", submitFeedback);

    await fetchQueryHistory();
  }

  function switchSubTab(tab) {
    activeSubTab = tab;
    var btnQ = document.getElementById("subtab-queries");
    var btnA = document.getElementById("subtab-audit");
    var panQ = document.getElementById("history-queries-panel");
    var panA = document.getElementById("history-audit-panel");

    if (btnQ) btnQ.classList.toggle("is-active", tab === "queries");
    if (btnA) btnA.classList.toggle("is-active", tab === "audit");
    if (panQ) panQ.classList.toggle("hidden", tab !== "queries");
    if (panA) panA.classList.toggle("hidden", tab !== "audit");

    refreshCurrentSubTab();
  }

  function refreshCurrentSubTab() {
    if (activeSubTab === "queries") {
      fetchQueryHistory();
    } else {
      fetchApprovalAudit();
    }
  }

  async function fetchQueryHistory() {
    var wrap = document.getElementById("history-table-wrap");
    if (!wrap) return;

    try {
      var res = await fetch(API_BASE + "/history?limit=50");
      if (!res.ok) {
        var errBody = await res.json().catch(function () { return {}; });
        throw new Error(errBody.detail || "HTTP " + res.status);
      }
      var historyItems = await res.json();

      if (!Array.isArray(historyItems) || historyItems.length === 0) {
        wrap.innerHTML = '<p class="empty-text">No query history records found.</p>';
        return;
      }

      var rows = historyItems.map(function (item) {
        var fbBadge = item.user_feedback
          ? `<span class="usa-tag ${item.user_feedback === 'helpful' ? 'usa-tag--success' : 'usa-tag--warning'}">${esc(item.user_feedback)}</span>`
          : `<button class="link-btn" onclick="HistoryView.openFeedback(${item.id})">Rate ›</button>`;

        var incidentLink = item.related_incident_id
          ? `<span class="usa-tag usa-tag--info" title="${esc(item.incident_title || '')}">INC #${item.related_incident_id}</span>`
          : '—';

        return `
          <tr>
            <td class="font-mono font-bold">#${item.id}</td>
            <td style="max-width: 300px; font-weight: 500;">${esc(item.question)}</td>
            <td class="font-mono">${esc(item.model_used || 'pipeline')}</td>
            <td class="font-mono">${item.execution_time_ms ? item.execution_time_ms.toFixed(0) + 'ms' : '—'}</td>
            <td>${incidentLink}</td>
            <td>${fbBadge}</td>
            <td class="font-mono">${item.created_at ? new Date(item.created_at).toLocaleString() : '—'}</td>
          </tr>
        `;
      }).join("");

      wrap.innerHTML = `
        <table class="usa-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Question</th>
              <th>Model</th>
              <th>Latency</th>
              <th>Linked Incident</th>
              <th>Feedback</th>
              <th>Timestamp</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    } catch (err) {
      wrap.innerHTML = `
        <div class="usa-alert usa-alert--error">
          <p class="usa-alert__heading">Query History Unavailable</p>
          <p>${esc(err.message)}</p>
          <p class="muted">PostgreSQL user query tracking database required.</p>
        </div>
      `;
    }
  }

  async function fetchApprovalAudit() {
    var wrap = document.getElementById("audit-table-wrap");
    if (!wrap) return;

    try {
      var res = await fetch(API_BASE + "/approval/audit?limit=50");
      if (!res.ok) {
        var errBody = await res.json().catch(function () { return {}; });
        throw new Error(errBody.detail || "HTTP " + res.status);
      }
      var auditList = await res.json();

      if (!Array.isArray(auditList) || auditList.length === 0) {
        wrap.innerHTML = '<p class="empty-text">No approval audit records found.</p>';
        return;
      }

      var rows = auditList.map(function (rec) {
        var isApproved = rec.status === "completed" || rec.status === "approved";
        var isRejected = rec.status === "rejected";
        var statusTag = isApproved ? "usa-tag--success" : isRejected ? "usa-tag--error" : "usa-tag--warning";

        return `
          <tr>
            <td class="font-mono font-bold">${esc(rec.proposal_id.slice(0, 10))}…</td>
            <td><span class="usa-tag ${statusTag}">${esc(rec.status)}</span></td>
            <td>
              <pre class="font-mono" style="margin: 0; padding: 4px; font-size: 12px; max-width: 400px; overflow-x: auto;"><code>${esc(rec.sql_query)}</code></pre>
            </td>
            <td class="font-mono">${(rec.tables || []).join(', ') || '—'}</td>
            <td class="font-mono">${esc(rec.actor || '—')}</td>
            <td class="font-mono">${esc(rec.dialect || 'postgresql')}</td>
            <td class="font-mono">${rec.decided_at ? new Date(rec.decided_at).toLocaleTimeString() : '—'}</td>
          </tr>
        `;
      }).join("");

      wrap.innerHTML = `
        <table class="usa-table">
          <thead>
            <tr>
              <th>Proposal ID</th>
              <th>Status</th>
              <th>SQL Query</th>
              <th>Tables</th>
              <th>Actor</th>
              <th>Dialect</th>
              <th>Decided</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    } catch (err) {
      wrap.innerHTML = `<div class="usa-alert usa-alert--error"><p>${esc(err.message)}</p></div>`;
    }
  }

  function openFeedback(queryId) {
    var modal = document.getElementById("feedback-modal");
    var idInput = document.getElementById("feedback-query-id");
    if (!modal || !idInput) return;
    idInput.value = queryId;
    modal.classList.remove("hidden");
  }

  function closeFeedbackModal() {
    var modal = document.getElementById("feedback-modal");
    if (modal) modal.classList.add("hidden");
    var status = document.getElementById("feedback-modal-status");
    if (status) status.textContent = "";
  }

  async function submitFeedback(e) {
    e.preventDefault();
    var queryId = document.getElementById("feedback-query-id").value;
    var ratingEl = document.querySelector('input[name="fb-rating"]:checked');
    var rating = ratingEl ? ratingEl.value : "helpful";
    var notes = document.getElementById("feedback-notes").value.trim();
    var status = document.getElementById("feedback-modal-status");

    try {
      var res = await fetch(API_BASE + `/history/${queryId}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feedback: rating, notes: notes || null })
      });
      var body = await res.json();
      if (!res.ok) throw new Error(body.detail || "HTTP " + res.status);
      closeFeedbackModal();
      await fetchQueryHistory();
    } catch (err) {
      status.textContent = "Failed to record feedback: " + err.message;
    }
  }

  global.HistoryView = {
    load: loadHistory,
    openFeedback: openFeedback
  };
})(window);

