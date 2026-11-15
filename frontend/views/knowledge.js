/**
 * Kubernetes SRE Query - Knowledge Base View Controller
 */
(function (global) {
  "use strict";

  function esc(str) {
    return md.escape(str || "");
  }

  var API_BASE = window.RAG_API_BASE || "";
  var currentPage = 1;
  var currentCategory = "";

  async function loadKnowledge() {
    var container = document.getElementById("panel-knowledge-content");
    if (!container) return;

    var isDemo = Boolean(global.__RAG_DEMO_ACTIVE__);
    var demoBadge = isDemo ? '<span class="demo-tag">DEMO DATA</span>' : '';

    container.innerHTML = `
      <div class="view-header">
        <div>
          <h1 class="view-title">Operational Knowledge Base ${demoBadge}</h1>
          <p class="view-subtitle">Indexed SRE runbooks, architectural policies, recovery playbooks, and vector corpus.</p>
        </div>
        <div class="header-controls">
          <button class="usa-button usa-button--outline btn-sm" id="btn-show-upload">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-upload"></use></svg>
            Upload Document
          </button>
          <button class="usa-button usa-button--outline btn-sm" id="btn-refresh-kb">
            <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-refresh"></use></svg>
            Refresh
          </button>
        </div>
      </div>

      <div id="kb-stats-grid" class="metrics-grid" style="margin-bottom: 24px;"></div>

      <div class="dashboard-split" style="margin-bottom: 24px;">
        <!-- Categories Section -->
        <div class="surface-card" style="flex: 0.8;">
          <div class="surface-card-header">
            <div class="card-title">Corpus Categories</div>
          </div>
          <div id="kb-categories-list" class="event-stream">
            <div class="loading-state"><span class="spinner"></span> Loading categories...</div>
          </div>
        </div>

        <!-- Ingestion Status -->
        <div class="surface-card" style="flex: 1.2;">
          <div class="surface-card-header">
            <div class="card-title">Ingestion & Sync Engine</div>
          </div>
          <div id="kb-ingestion-status" style="font-size: 13.5px;">
            <div class="loading-state"><span class="spinner"></span> Checking ingestion engine...</div>
          </div>
        </div>
      </div>

      <!-- Paginated Documents Table -->
      <div class="surface-card">
        <div class="surface-card-header">
          <div class="card-title">Indexed Runbooks & Documents</div>
          <div style="display: flex; gap: 8px;">
            <select id="kb-cat-filter" class="usa-select" style="font-size: 13px; padding: 4px;">
              <option value="">All Categories</option>
            </select>
          </div>
        </div>
        <div id="kb-docs-table-wrap" class="table-wrap">
          <div class="loading-state"><span class="spinner"></span> Loading document catalog...</div>
        </div>
        <div id="kb-pagination" class="sql-pagination"></div>
      </div>

      <!-- Upload Modal -->
      <div id="kb-upload-modal" class="modal-backdrop hidden">
        <div class="modal-box">
          <div class="modal-header">
            <h3>Upload SRE Document</h3>
            <button class="modal-close" id="btn-close-upload">&times;</button>
          </div>
          <form id="kb-upload-form" class="modal-body">
            <p class="muted" style="font-size: 13.5px; margin-top: 0;">
              Upload Markdown (.md), PDF, Word (.docx), or Text files up to 20MB. Document chunks will be extracted and embedded automatically.
            </p>
            <div style="margin: 14px 0;">
              <label class="usa-label" for="kb-file-input">
                <span>Select File *</span>
                <input type="file" id="kb-file-input" class="usa-input" accept=".md,.markdown,.pdf,.docx,.txt,.csv,.html,.htm,.json" required />
              </label>
            </div>
            <div style="margin: 14px 0;">
              <label class="usa-label" for="kb-custom-docid">
                <span>Custom Document ID (optional, replaces existing)</span>
                <input type="text" id="kb-custom-docid" class="usa-input" placeholder="e.g. runbook_k8s_restart" />
              </label>
            </div>
            <p id="kb-upload-status" class="note text-critical"></p>
            <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px;">
              <button type="button" class="usa-button usa-button--outline btn-sm" id="btn-cancel-upload">Cancel</button>
              <button type="submit" class="usa-button btn-sm" id="btn-submit-upload">Upload & Index</button>
            </div>
          </form>
        </div>
      </div>

      <!-- Document Detail Drawer -->
      <div id="kb-doc-drawer" class="drawer hidden">
        <div class="drawer-header">
          <h3 id="drawer-doc-title">Document Details</h3>
          <button class="drawer-close" id="btn-close-doc-drawer">&times;</button>
        </div>
        <div id="drawer-doc-body" class="drawer-body"></div>
      </div>
    `;

    document.getElementById("btn-refresh-kb").addEventListener("click", refreshAll);
    document.getElementById("btn-show-upload").addEventListener("click", function () {
      document.getElementById("kb-upload-modal").classList.remove("hidden");
    });
    document.getElementById("btn-close-upload").addEventListener("click", closeUploadModal);
    document.getElementById("btn-cancel-upload").addEventListener("click", closeUploadModal);
    document.getElementById("btn-close-doc-drawer").addEventListener("click", function () {
      document.getElementById("kb-doc-drawer").classList.add("hidden");
    });
    document.getElementById("kb-upload-form").addEventListener("submit", handleUploadSubmit);

    await refreshAll();
  }

  function closeUploadModal() {
    var modal = document.getElementById("kb-upload-modal");
    if (modal) modal.classList.add("hidden");
    var status = document.getElementById("kb-upload-status");
    if (status) status.textContent = "";
  }

  async function refreshAll() {
    await Promise.allSettled([
      fetchStats(),
      fetchCategories(),
      fetchIngestionStatus(),
      fetchDocuments()
    ]);
  }

  async function fetchStats() {
    var grid = document.getElementById("kb-stats-grid");
    if (!grid) return;
    try {
      var res = await fetch(API_BASE + "/api/knowledge/stats");
      if (!res.ok) throw new Error("Stats HTTP " + res.status);
      var data = await res.json();
      var inv = data.inventory || {};
      var idx = data.indexing || {};

      grid.innerHTML = `
        <div class="metric-card">
          <div class="metric-label">Total Documents</div>
          <div class="metric-value font-mono">${inv.total_documents || 0}</div>
          <div class="metric-meta text-success font-mono">Catalogued</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Vector Chunks</div>
          <div class="metric-value font-mono">${idx.total_chunks || 0}</div>
          <div class="metric-meta text-muted font-mono">Embedded in Qdrant</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Embedding Dimension</div>
          <div class="metric-value font-mono">${idx.embedded_dimension || 1536}</div>
          <div class="metric-meta text-muted font-mono">Dense representation</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Active Collection</div>
          <div class="metric-value font-mono" style="font-size: 16px;">${(data.source_information && data.source_information.active_collection) || 'default'}</div>
          <div class="metric-meta font-mono">Qdrant collection</div>
        </div>
      `;
    } catch (err) {
      grid.innerHTML = `<div class="usa-alert usa-alert--warning"><p>Knowledge stats unavailable: ${esc(err.message)}</p></div>`;
    }
  }

  async function fetchCategories() {
    var list = document.getElementById("kb-categories-list");
    var filterEl = document.getElementById("kb-cat-filter");
    if (!list) return;

    try {
      var res = await fetch(API_BASE + "/api/knowledge/categories");
      if (!res.ok) throw new Error("Categories HTTP " + res.status);
      var categories = await res.json();

      if (!Array.isArray(categories) || categories.length === 0) {
        list.innerHTML = '<p class="empty-text">No categories registered.</p>';
        return;
      }

      list.innerHTML = categories.map(function (c) {
        return `
          <div class="event-item" style="cursor: pointer;" onclick="KnowledgeView.filterCategory('${esc(c.category)}')">
            <div class="event-badge">
              <span class="usa-tag usa-tag--info font-mono">${esc(c.category)}</span>
            </div>
            <div class="event-body">
              <div class="event-msg">${c.document_count} documents · ${c.indexed_chunk_count} chunks</div>
            </div>
          </div>
        `;
      }).join("");

      if (filterEl) {
        filterEl.innerHTML = '<option value="">All Categories</option>' +
          categories.map(function (c) {
            return `<option value="${esc(c.category)}"${c.category === currentCategory ? ' selected' : ''}>${esc(c.category)} (${c.document_count})</option>`;
          }).join("");
        filterEl.onchange = function () {
          currentCategory = filterEl.value;
          currentPage = 1;
          fetchDocuments();
        };
      }
    } catch (err) {
      list.innerHTML = `<p class="muted">Categories unavailable: ${esc(err.message)}</p>`;
    }
  }

  async function fetchIngestionStatus() {
    var statusEl = document.getElementById("kb-ingestion-status");
    if (!statusEl) return;
    try {
      var res = await fetch(API_BASE + "/api/knowledge/ingestion/status");
      if (!res.ok) throw new Error("Ingestion HTTP " + res.status);
      var data = await res.json();

      var metrics = data.latest_run_metrics || {};
      statusEl.innerHTML = `
        <table class="usa-table" style="font-size: 13px;">
          <tr><td><strong>Engine Status:</strong></td><td><span class="status-indicator status-healthy">${esc(data.current_operation_status || 'idle')}</span></td></tr>
          <tr><td><strong>Last Successful Sync:</strong></td><td class="font-mono">${data.last_successful_ingestion ? new Date(data.last_successful_ingestion).toLocaleString() : '—'}</td></tr>
          <tr><td><strong>Indexed Files:</strong></td><td class="font-mono">${metrics.successful_files || 0}</td></tr>
          <tr><td><strong>Failed Files:</strong></td><td class="font-mono">${metrics.failed_files || 0}</td></tr>
        </table>
      `;
    } catch (err) {
      statusEl.innerHTML = `<p class="muted">Ingestion status unavailable: ${esc(err.message)}</p>`;
    }
  }

  var cachedDocsList = [];

  async function fetchDocuments() {
    var wrap = document.getElementById("kb-docs-table-wrap");
    var pagination = document.getElementById("kb-pagination");
    if (!wrap) return;

    var params = new URLSearchParams();
    params.set("page", currentPage.toString());
    params.set("page_size", "10");
    if (currentCategory) params.set("category", currentCategory);

    try {
      var res = await fetch(API_BASE + "/api/knowledge/documents?" + params.toString());
      if (!res.ok) throw new Error("Documents HTTP " + res.status);
      var data = await res.json();

      cachedDocsList = data.items || [];
      if (cachedDocsList.length === 0) {
        wrap.innerHTML = '<p class="empty-text">No documents found matching category.</p>';
        if (pagination) pagination.innerHTML = '';
        return;
      }

      var rows = cachedDocsList.map(function (doc, idx) {
        return `
          <tr class="clickable-row" onclick="KnowledgeView.showDocDetail(${idx})">
            <td class="font-mono font-bold">${esc(doc.document_id)}</td>
            <td>${esc(doc.title)}</td>
            <td class="font-mono">${esc(doc.category || '—')}</td>
            <td class="font-mono"><span class="usa-tag">${esc(doc.file_type)}</span></td>
            <td class="font-mono">${doc.indexed_chunk_count || 0}</td>
            <td class="font-mono">${new Date(doc.updated_at || doc.created_at).toLocaleDateString()}</td>
            <td>
              <button class="link-btn text-critical" onclick="event.stopPropagation(); KnowledgeView.confirmDeleteDoc('${esc(doc.document_id)}')">Delete</button>
            </td>
          </tr>
        `;
      }).join("");

      wrap.innerHTML = `
        <table class="usa-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Document Title</th>
              <th>Category</th>
              <th>Format</th>
              <th>Chunks</th>
              <th>Updated</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;

      if (pagination) {
        pagination.innerHTML = `
          <span>Showing page <b>${data.page}</b> of <b>${data.total_pages || 1}</b> (${data.total} total items)</span>
          <div style="display: flex; gap: 8px;">
            <button class="usa-button usa-button--outline btn-sm" ${data.page <= 1 ? 'disabled' : ''} onclick="KnowledgeView.changePage(${data.page - 1})">‹ Previous</button>
            <button class="usa-button usa-button--outline btn-sm" ${data.page >= data.total_pages ? 'disabled' : ''} onclick="KnowledgeView.changePage(${data.page + 1})">Next ›</button>
          </div>
        `;
      }
    } catch (err) {
      wrap.innerHTML = `<div class="usa-alert usa-alert--error"><p>${esc(err.message)}</p></div>`;
    }
  }

  function changePage(newPage) {
    currentPage = newPage;
    fetchDocuments();
  }

  function filterCategory(cat) {
    currentCategory = cat;
    currentPage = 1;
    var filterEl = document.getElementById("kb-cat-filter");
    if (filterEl) filterEl.value = cat;
    fetchDocuments();
  }

  function showDocDetail(index) {
    var doc = cachedDocsList[index];
    if (!doc) return;

    var drawer = document.getElementById("kb-doc-drawer");
    var title = document.getElementById("drawer-doc-title");
    var body = document.getElementById("drawer-doc-body");
    if (!drawer || !body) return;

    title.textContent = doc.title;
    body.innerHTML = `
      <div class="drawer-section">
        <div class="drawer-label">Metadata</div>
        <table class="usa-table" style="font-size: 13px;">
          <tr><td><strong>ID:</strong></td><td class="font-mono">${esc(doc.document_id)}</td></tr>
          <tr><td><strong>Category:</strong></td><td class="font-mono">${esc(doc.category || '—')}</td></tr>
          <tr><td><strong>Format:</strong></td><td class="font-mono">${esc(doc.file_type)}</td></tr>
          <tr><td><strong>Chunks:</strong></td><td class="font-mono">${doc.indexed_chunk_count}</td></tr>
          <tr><td><strong>Content Hash:</strong></td><td class="font-mono">${esc(doc.content_hash || '—')}</td></tr>
          <tr><td><strong>Source URL:</strong></td><td class="font-mono">${doc.source_url ? `<a href="${doc.source_url}" target="_blank" rel="noopener noreferrer">${esc(doc.source_url)} ↗</a>` : '—'}</td></tr>
        </table>
      </div>
      <div class="drawer-section">
        <button class="usa-button btn-sm" onclick="Router.navigateTo('lab'); setTimeout(function(){ document.getElementById('lab-query').value = '${esc(doc.title)}'; }, 100);">
          <svg class="icon icon-sm" aria-hidden="true"><use href="#icon-search"></use></svg>
          Search Chunks in Retrieval Lab
        </button>
      </div>
    `;

    drawer.classList.remove("hidden");
  }

  async function handleUploadSubmit(e) {
    e.preventDefault();
    var fileInput = document.getElementById("kb-file-input");
    var customIdInput = document.getElementById("kb-custom-docid");
    var status = document.getElementById("kb-upload-status");
    var submitBtn = document.getElementById("btn-submit-upload");

    if (!fileInput.files || fileInput.files.length === 0) return;
    var file = fileInput.files[0];

    var formData = new FormData();
    formData.append("file", file);
    if (customIdInput.value.trim()) {
      formData.append("document_id", customIdInput.value.trim());
    }

    submitBtn.disabled = true;
    status.textContent = "Uploading and indexing document...";

    try {
      var res = await fetch(API_BASE + "/documents/upload", {
        method: "POST",
        body: formData
      });
      var body = await res.json();
      if (!res.ok) {
        throw new Error(body.detail || "Upload failed with HTTP " + res.status);
      }
      closeUploadModal();
      alert("Success: " + (body.message || "Document uploaded and indexed successfully"));
      await refreshAll();
    } catch (err) {
      status.textContent = "Error: " + err.message;
    } finally {
      submitBtn.disabled = false;
    }
  }

  async function confirmDeleteDoc(docId) {
    if (!confirm(`Are you sure you want to delete document '${docId}'? This will remove all vector embeddings.`)) {
      return;
    }

    try {
      var res = await fetch(API_BASE + `/documents/${encodeURIComponent(docId)}`, {
        method: "DELETE"
      });
      var body = await res.json();
      if (!res.ok) {
        if (res.status === 403) {
          alert("403 Forbidden: Built-in corpus documents cannot be deleted.");
        } else {
          alert("Delete failed: " + (body.detail || "HTTP " + res.status));
        }
        return;
      }
      alert(body.message || "Document deleted successfully.");
      await refreshAll();
    } catch (err) {
      alert("Delete request failed: " + err.message);
    }
  }

  global.KnowledgeView = {
    load: loadKnowledge,
    changePage: changePage,
    filterCategory: filterCategory,
    showDocDetail: showDocDetail,
    confirmDeleteDoc: confirmDeleteDoc
  };
})(window);

