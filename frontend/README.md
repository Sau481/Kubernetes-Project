# Kubernetes SRE Copilot & Enterprise Operations Console - Frontend

Modern, enterprise-grade Kubernetes operations console and Advanced RAG interface designed after the "Editorial Industrial Operations Console" design language.

## Architecture & Technology

- **Pure Zero-Build Architecture**: Built using vanilla HTML5, modern CSS3 (custom properties, responsive grid/flexbox), and modular JavaScript (ES6+).
- **Zero Runtime CDN Dependencies**: Fully functional on locked-down networks with self-contained inline SVG sprites and robust system font stacks.
- **Client-Side Hash Router**: Seamless routing between 12 operations views (`#/overview`, `#/ask`, `#/cluster`, `#/pods`, `#/deployments`, `#/events`, `#/incidents`, `#/lab`, `#/knowledge`, `#/history`, `#/performance`, `#/settings`) while preserving query parameters such as `?demo=1`.
- **RCA Structured Synthesis**: Client-side parsing of structured 9-section Root Cause Analysis markdown (`### Incident Summary`, `### Current Status`, `### What Is Happening?`, `### Root Cause`, `### Expected vs Actual Behaviour`, `### Impact Analysis`, `### Recommended Resolution`, `### Verification`, `### Related Knowledge`) with copyable technical code blocks.
- **Human-In-The-Loop Approval**: Strict confirmation gate for database queries (`POST /approve`) with full query preview, rationale, operator notes, and trace visibility.

---

## Running the Application

### 1. Isolated Demo Mode (No backend, clusters, or Docker required)

Start a simple static HTTP server:

```bash
python -m http.server 5500 --directory frontend
```

Then open in your browser:
**`http://localhost:5500/?demo=1`**

#### Demo Mode Guarantees
- Replaces `window.fetch` with an in-page router; **zero outbound network requests**.
- High-fidelity fixtures for all 12 views matching verified backend Pydantic models and raw Kubernetes API structures.
- Realistic simulated latency (200–500ms).
- Failure simulation flags:
  - `?demo=1&sim=k8s-down` — Simulates Kubernetes API control plane timeout (HTTP 500).
  - `?demo=1&sim=db-down` — Simulates PostgreSQL incident/history database outage (HTTP 500).
  - `?demo=1&sim=offline` — Simulates total network offline (fetch reject).

### 2. Live Production Mode (With FastAPI Backend)

The frontend is served directly by the FastAPI backend at `http://127.0.0.1:8000/` via `_NoCacheStaticFiles(html=True)`. All asset paths are relative.

---

## Directory Structure

```
frontend/
├── index.html          # Application shell, SVG sprite, modular screen containers
├── styles.css          # Editorial Industrial design system tokens & responsive layouts
├── markdown.js        # Minimal CommonMark escape-first markdown parser
├── app.js             # Core application controller, Ask Copilot, and Retrieval Lab
├── router.js          # Client-side hash router with parameter preservation
├── demo-data.js       # Complete mock fixtures matching verified backend schemas
├── demo.js            # Zero-network mock fetch router and failure simulator
└── views/
    ├── overview.js    # Cluster Operations dashboard & live metric cards
    ├── cluster.js     # Cluster Explorer, Pods table & drawer, Deployments, Log viewer
    ├── incidents.js   # Incident Management board & postmortem drawer
    ├── knowledge.js   # Knowledge Base statistics, catalog, upload & delete
    ├── history.js     # Query history logs, feedback rating, and approval audit log
    ├── performance.js # Multi-tier cache statistics & cache flush controls
    └── settings.js    # Visual theme switcher (Light/Dark) & API status
```
