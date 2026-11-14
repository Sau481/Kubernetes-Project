# SRE Copilot - Frontend

This directory contains the user-facing web dashboard for the Kubernetes SRE Copilot.

## Architecture

The frontend is built as a lightweight, zero-build, responsive single-page web application using modern vanilla HTML5, CSS3, and JavaScript (ES6+):

* **`index.html`**: Semantic layout containing the Chat Copilot view, Live Cluster Telemetry viewer, Incident Review board, and Retrieval Lab comparison workbench.
* **`app.js`**: Client-side application controller handling:
  * Chat submission, streaming, and conversation session persistence (`thread_id`).
  * Live cluster diagnostics visualization and error code inspectors.
  * Human-in-the-loop Text2SQL approval modals (`/approve`).
  * Real-time user feedback tracking (thumbs up/down) synced with PostgreSQL.
* **`markdown.js`**: Markdown parser supporting tables, callouts, and inline citation chips `[1]`, `[2]`.
* **`styles.css`**: Professional SRE dashboard styling with dark mode, responsive grid, status badges, and incident cards.

## Communication with Backend

The frontend communicates with the FastAPI backend over REST:
* `POST /ask` — Submit operational and troubleshooting questions.
* `GET /history` — Retrieve query history and linked incidents.
* `GET /k8s/summary`, `/k8s/pods`, `/k8s/events` — Live Kubernetes telemetry.
* `GET /incidents` — View auto-detected and recorded cluster incidents.
* `POST /approve` — Human-in-the-loop approval for mutating database operations.

## Running

The frontend is automatically served by the FastAPI backend at `http://127.0.0.1:8000/`. No separate Node.js / npm build step is required.

