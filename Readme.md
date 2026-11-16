# Kubernetes SRE Copilot & Enterprise Advanced RAG

A production-grade **Site Reliability Engineering (SRE) Copilot** and **Advanced Retrieval-Augmented Generation (RAG)** engine for Kubernetes cluster operations. Built with **LangGraph**, **FastAPI**, **Qdrant**, **PostgreSQL**, and **Kubernetes API** — combining live cluster diagnostics, structured incident records, hybrid dense/sparse vector retrieval, cross-encoder reranking, and a 9-part Root Cause Analysis (RCA) pipeline.

---

## Architecture Overview

```mermaid
flowchart TD
    User([User / SRE Query]) --> GuardrailsIn[9-Layer Guardrails Pipeline]
    GuardrailsIn --> ExactCache{Exact & Semantic Cache}
    ExactCache -- Hit --> CachedResponse([Cached Response])
    ExactCache -- Miss --> Router{Query Router}

    Router -- "Live Cluster / RCA / Hybrid" --> RetrieveNode[Retrieve & Diagnose Node]
    Router -- "Structured Incident SQL" --> Text2SQL[Text2SQL Generator & Gate]

    subgraph MultiSourceData ["Multi-Source Data Retrieval"]
        direction TB
        K8sAPI[("Live Kubernetes API<br/>Pods, Nodes, Logs, Events, Exit Codes")]
        Postgres[("PostgreSQL Ops DB<br/>Incidents, Clusters, History")]
        QdrantStore[("Qdrant Hybrid Vector Store<br/>Dense BGE + BM25 Runbooks")]
        TavilySearch[("Tavily Web Search<br/>External Fallback Only")]
    end

    RetrieveNode --> MultiSourceData
    MultiSourceData --> DiagnosticChunks[Prioritized Diagnostic & Knowledge Chunks]
    DiagnosticChunks --> CRAG[CRAG Corrective Grader]
    CRAG --> GenerateNode[Generate Node<br/>9-Part SRE RCA Synthesis]
    Text2SQL --> GenerateNode
    GenerateNode --> SelfRAG[Self-RAG Critique & Citation Check]
    SelfRAG --> GuardrailsOut[Outbound Guardrails & Egress Filter]
    GuardrailsOut --> FinalResponse([Structured SRE RCA Response])
```

---

## Key Capabilities

### 1. Multi-Source Telemetry & Prioritized Retrieval
The system synthesizes live cluster state with historical and documented knowledge:
- **Kubernetes API (Highest Priority for Live State):** Inspects live cluster telemetry in real time — node conditions, namespace health, pod phases, container restart counts, waiting/termination states, exit codes (e.g. exit 137 OOMKilled, exit 1 crash), warning events, and previous container crash logs (`--previous`).
- **PostgreSQL Database:** Retrieves structured incident history, severity tracking (SEV1–SEV4), affected infrastructure resources, past root cause analyses, and audit logs.
- **Qdrant Vector Store:** Performs hybrid dense + sparse retrieval over Kubernetes architecture docs and troubleshooting runbooks with cross-encoder reranking (`ms-marco-MiniLM-L-6-v2`).
- **Tavily Search:** Active external search invoked only when internal operational runbooks and cluster metrics are insufficient.
- **Strict Read-Only Access:** Never modifies cluster resources, and never fabricates telemetry when APIs or clusters are offline.

### 2. 9-Part SRE Root Cause Analysis (RCA) Output
For troubleshooting and operational queries, the Copilot generates a structured, enterprise-grade RCA report:
1. `### Incident Summary` — Resource name, namespace, severity level, and current operational state.
2. `### Current Status` — Actual live telemetry (container status, restart count, node allocation, IP).
3. `### What Is Happening?` — Clear explanation of the observed operational failure.
4. `### Root Cause` — Evidence-backed findings from container exit codes, termination reasons, events, and logs.
5. `### Expected vs Actual Behaviour` — Direct contrast between expected workload state and observed failure.
6. `### Impact Analysis` — Blast radius, dependent services, endpoints, and customer impact.
7. `### Recommended Resolution` — Actionable, step-by-step remediation commands and manifest corrections.
8. `### Verification` — Exact `kubectl` and health-check commands to verify resolution.
9. `### Related Knowledge` — Referenced runbooks, troubleshooting docs, and past incident records.

---

## Clean Folder Structure

The project features a clean, modular structure with strictly separated `frontend` and `backend`:

```
Kubernetes-Advanced-rag-/
├── alembic/                    # Database migrations for PostgreSQL SRE schema
├── assets/                     # Architecture diagrams and UI workflow screenshots
├── backend/                    # Dedicated backend entrypoint and service configs
│   ├── Dockerfile              # Container definition for backend service
│   ├── main.py                 # FastAPI backend startup script
│   ├── README.md               # Backend module documentation
│   └── requirements.txt        # Backend dependencies
├── data/                       # Local corpus, Qdrant storage, and incident seeds
├── docs/                       # Project documentation, benchmarks, and runbook guides
├── frontend/                   # Standalone frontend web application
│   ├── app.js                  # Frontend client logic, streaming, and trace rendering
│   ├── index.html              # SRE Copilot dashboard UI (USWDS design)
│   ├── markdown.js             # Client-side Markdown renderer
│   ├── README.md               # Frontend UI documentation
│   └── styles.css              # Responsive styling and SRE console theme
├── scripts/                    # Operational helpers (cluster setup, DB seeding, evaluation)
├── src/                        # Core Python application package
│   └── advanced_rag/
│       ├── api/                # FastAPI router, endpoints (/ask, /retrieve, /documents)
│       ├── db/                 # PostgreSQL SQLAlchemy models, session manager, schema
│       ├── graph/              # LangGraph multi-agent graph (builder, nodes, state)
│       ├── guardrails/         # 9-layer input/output security and safety pipeline
│       ├── ingestion/          # Markdown chunker, metadata extractor, and Qdrant indexer
│       ├── k8s/                # Live Kubernetes diagnostics and read-only API client
│       ├── llm/                # LLM clients (Groq, Ollama, Gemini) and SRE RCA prompts
│       ├── retrieval/          # Hybrid vector search, BM25, cross-encoder reranker
│       └── text2sql/           # Text-to-SQL converter and human approval gate
├── tests/                      # Unified test suite
│   └── test_cluster_queries.py # Comprehensive suite of realistic cluster queries
├── .dockerignore
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── QUICK_START.md
├── Readme.md
├── requirements.txt
└── run.ps1
```

---

## Intelligent Query Classification & Routing

The system classifies every incoming query into one of 8 distinct operational intents and routes to the most accurate data source:

| Intent Category | Primary Data Source | Typical Query Scenarios |
| :--- | :--- | :--- |
| **Live K8s Troubleshooting** | **Kubernetes API** (Pods, Events, Logs) | Deep inspection of specific pods, exit codes, CrashLoopBackOff, OOMKilled, ImagePullBackOff |
| **Cluster-Wide Analysis** | **Kubernetes API** (Cluster Scans) | Cross-namespace scans, node pressure, high restart counts, failed container logs |
| **Historical Incident Analysis**| **PostgreSQL** (Incidents, Resolutions) | Past incident root causes, resolution runbooks, historical SEV1-4 audits |
| **PostgreSQL Queries (Text2SQL)**| **PostgreSQL** (Structured Records) | Aggregations, incident count by severity, downtime metrics |
| **Qdrant Runbook Retrieval** | **Qdrant Vector Store** (Hybrid Search) | Architecture specs, runbooks, remediation procedures |
| **Cache Status & Statistics** | **In-Process / Redis Cache** | Live cache hit rates, entry count, memory usage |
| **General Knowledge** | **RAG Knowledge Base / LLM** | Kubernetes core concepts, controller patterns, best practices |
| **External Documentation** | **Tavily Web Search** (Selective Fallback) | CVE advisories, upstream GitHub issues, external vendor docs |

---

## Master Catalogue of Cluster Queries

The Copilot is thoroughly tested against realistic operational queries that SREs and platform engineers ask daily:

| Query Domain | Example Operational Queries Tested |
| :--- | :--- |
| **Pod Crash & BackOff** | `"Why is crashloop-demo pod failing in fault-lab namespace?"`<br/>`"Why is crashloop-demo failing with CrashLoopBackOff?"` |
| **OOMKilled & Memory Exceeded** | `"Why did oomkill-demo pod terminate with exit code 137 in fault-lab?"`<br/>`"What are the CPU and memory limits configured for oomkill-demo?"` |
| **Image & Registry Failures** | `"Why is imagepull-demo stuck in ImagePullBackOff or ErrImagePull?"`<br/>`"Is imagepull-demo failing due to missing image tag or registry auth?"` |
| **Cluster & Namespace Scans** | `"What pods are in CrashLoopBackOff across the cluster?"`<br/>`"Show all pods failing, restarting, or not ready in fault-lab"`<br/>`"Are any pods currently OOMKilled across any namespace?"`<br/>`"Show the previous logs of all failed containers across namespaces"` |
| **Nodes & Infrastructure** | `"Check node status and verify if all worker nodes are Ready"`<br/>`"Are any nodes experiencing DiskPressure or MemoryPressure?"` |
| **Deployments & Rollouts** | `"Why is the backend deployment failing to progress its replica count?"`<br/>`"Inspect the payment-service deployment rollout status"` |
| **Networking & Services** | `"Inspect postgres service in database namespace and verify endpoints"`<br/>`"Check if coredns pods in kube-system are running and healthy"` |
| **Core Database & State** | `"Inspect postgres-0 in database namespace and show health status"`<br/>`"Why is backend-service restarting repeatedly in default namespace?"` |
| **Historical Incidents & SQL** | `"What was the root cause and troubleshooting action for incident #46?"`<br/>`"Show all active SEV1 and SEV2 incidents recorded for fault-lab"`<br/>`"How many sev1 incidents occurred in the last 30 days?"` |
| **Runbooks & Best Practices** | `"How to resolve CrashLoopBackOff caused by missing environment variable"`<br/>`"How do I configure memory limits in kubernetes?"`<br/>`"Pod lifecycle phases documentation"` |
| **Cache Performance** | `"What is the cache status and hit rate?"`<br/>`"Show me application cache statistics"` |

---

## Getting Started

### 1. Environment Configuration

Copy the example environment file and configure your API keys:

```powershell
Copy-Item .env.example .env
```

Key environment variables in `.env`:
- `LLM_PROVIDER`: `groq` (default free tier), `ollama` (local private), or `gemini`
- `GROQ_API_KEY`: Your Groq API key
- `KUBERNETES_ENABLED`: `true` (enables live cluster telemetry)
- `POSTGRES_USER`: `sreadmin`
- `POSTGRES_PASSWORD`: `ChangeMe_2026_Strong!`
- `POSTGRES_DB`: `sre_copilot`
- `POSTGRES_HOST`: `127.0.0.1`
- `POSTGRES_PORT`: `5432`

### 2. Run the Test Suite

Run the single, comprehensive test suite covering all operational queries:

```powershell
.\venv\Scripts\python.exe -m pytest tests/test_cluster_queries.py -v
```

All 31 test methods and 19 subtests validate:
- **Intelligent Intent Categories:** Live K8s troubleshoot, cluster scan, historical incidents, SQL, runbooks, document metadata, cache stats, general knowledge.
- **Dedicated No LLM Mode:** 100% deterministic retrieval and structured report generation without invoking Groq, Ollama, Gemini, or any language model.
- **Live Kubernetes Data in No LLM Mode:** Extracts live Pods, Nodes, Deployments, Services, Warning events, and previous container logs (`--previous`) directly from the cluster API.
- **PostgreSQL Incident Records:** Structured extraction of historical incident root causes and troubleshooting actions.
- **Document Metadata Registry:** Instant inspection of registered/indexed documents from application storage.
- **Query Relevance & Noise Filtering:** Strict filtering that drops unrelated runbooks and generic documentation.
- **Graceful Fallback:** Clearly explains what specific information is missing if no data matches instead of returning unrelated passages.
- **Accurate Resource Identification:** Exact target identification (pod, deployment, service, node) without arbitrary workload substitution.
- **Checkpointer Resilience:** Reconnection handling for PostgreSQL pools.

### 3. Run the SRE Copilot Backend & UI

Start the application using the backend entrypoint:

```powershell
.\venv\Scripts\python.exe backend/main.py
```

Or via Uvicorn:

```powershell
.\venv\Scripts\python.exe -m uvicorn advanced_rag.api.main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser to:
- **SRE Copilot Dashboard:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Interactive OpenAPI Documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Live Cluster Lab Setup (Kind)

If you are using a local Kubernetes cluster with Kind:

```powershell
# 1. Forward PostgreSQL port from the database namespace
kubectl port-forward -n database svc/postgres 5432:5432

# 2. Verify cluster nodes and workloads in the fault-lab namespace
kubectl get nodes
kubectl get pods -n fault-lab
kubectl get pods -n database
```

---

## SRE User Interface

The web interface provides an interactive operational cockpit:
- **Copilot Chat:** Streaming responses with complete 9-part RCA breakdown.
- **Pipeline Trace:** Step-by-step visibility into Guardrails, Cache, Router, Retrieval, and Self-RAG evaluation.
- **Retrieval Lab:** Inspect raw chunks retrieved from Qdrant and live cluster diagnostics side-by-side.
- **Human-in-the-Loop Approval:** Approval gate for Text2SQL queries against the incident database.

## Project Origin & Acknowledgements

This project builds upon the foundational Advanced RAG and Kubernetes SRE Copilot implementation originally developed in:

**Original Repository:** [Kubernetes Advanced RAG — Atharv](https://github.com/WAtharv/Kubernetes-Advanced-rag-)

The original repository established the core RAG foundation, including document ingestion, hybrid retrieval, knowledge-base integration, and Text2SQL capabilities.

This repository was created as a continuation of that foundation, with further development and enhancements to the Kubernetes SRE Copilot, including live cluster diagnostics, operational data integration, advanced reasoning workflows, and an expanded application architecture.

Credit and acknowledgement to the original repository and its foundational implementation.

![K8s SRE UI](./assets/k8s_sre_ui_1.png)
![K8s SRE UI Diagnostics](./assets/k8s_sre_ui_2.png)
