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

### Project Workflow Diagram

![Project Workflow](./assets/Project%20Workflow.png)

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

## Getting Started & Running the Project

### 1. Environment Configuration

Copy the example environment file and configure your API keys:

```powershell
Copy-Item .env.example .env
```

Key environment variables in `.env`:
- `LLM_PROVIDER`: `groq` (default free tier), `ollama` (local private), or `gemini`
- `GROQ_API_KEY` / `GEMINI_API_KEY`: Your LLM provider API key
- `KUBERNETES_ENABLED`: `true` (enables live cluster telemetry)
- `POSTGRES_USER`: `sreadmin`
- `POSTGRES_PASSWORD`: `ChangeMe_2026_Strong!`
- `POSTGRES_DB`: `sre_copilot`
- `POSTGRES_HOST`: `127.0.0.1`
- `POSTGRES_PORT`: `5432`

### 2. Quick Start (One-Command Runner)

Use `run.ps1` to automatically create `.venv` (via `uv`), install dependencies, copy `.env` if missing, ingest the corpus, seed the operations database, and start the FastAPI + Web UI server:

```powershell
# Setup if needed, ingest corpus, and serve on the first free port (default 8000)
.\run.ps1

# Offline mode (pure-Python BM25 keyword retrieval, no API key or network needed)
.\run.ps1 -Offline

# Force a specific port
.\run.ps1 -Port 8010

# Rebuild the Qdrant index and operations database from data/corpus
.\run.ps1 -Reingest

# Force reinstall dependencies
.\run.ps1 -Install
```

### 3. Manual Setup & Run Commands

If you prefer running each step manually:

```powershell
# 1. Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[eval,dev]"

# 2. Index the knowledge corpus and seed the operations database
.\.venv\Scripts\python.exe -m advanced_rag.ingestion.cli --seed-sql
# Or using the installed console script:
rag-ingest --seed-sql

# 3. (Optional) Forward PostgreSQL from the Kind cluster if using cluster-hosted Postgres
kubectl port-forward -n database svc/postgres 5432:5432

# 4. Start the SRE Copilot Backend & UI
.\.venv\Scripts\python.exe backend/main.py
```

Alternative backend launch commands:

```powershell
# Via Uvicorn with hot-reload
.\.venv\Scripts\python.exe -m uvicorn advanced_rag.api.main:app --host 127.0.0.1 --port 8000 --reload

# Via installed CLI entrypoint
rag-api
```

Open your browser to:
- **SRE Copilot Dashboard:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Interactive OpenAPI Documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 4. Run with Docker Compose

```powershell
# Infrastructure only (Qdrant + PostgreSQL + Redis)
docker compose up -d

# Full end-to-end stack (builds image, runs ingestion, starts API + UI on :8000)
docker compose --profile app up --build
```

### 5. Run the Test Suite

Run the comprehensive test suite covering all operational queries:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_cluster_queries.py -v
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

---

## Kubernetes Cluster Setup -- Command Reference

This section collects the PowerShell commands used for the setup, verification, and inspection of the local Kind Kubernetes environment for the SRE Copilot project.

> **Important:** The confirmed advanced cluster is `rag-advanced`, with one control-plane node and two worker nodes, using Kubernetes `v1.32.2`. A separate older cluster named `rag-cluster` also exists. Commands marked **reference only** are standard setup commands; use them only if you are intentionally creating a new cluster. Do not run cluster-creation or deletion commands against the existing cluster just to inspect it.

### 1. Start Docker Desktop

```powershell
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
```

Check that the Docker engine is available:

```powershell
docker info
docker version
```

### 2. Check Kind Installation and Existing Clusters

```powershell
kind version
kind get clusters
```

List Docker containers, including stopped containers:

```powershell
docker ps -a --format "table {{.Names}}\t{{.Status}}"
```

List only running containers:

```powershell
docker ps
```

The advanced cluster's Kind node containers are:
- `rag-advanced-control-plane`
- `rag-advanced-worker`
- `rag-advanced-worker2`

The older cluster also has `rag-cluster-control-plane`.

### 3. Kind Configuration for a Three-Node Cluster

The following is an example Kind configuration for one control-plane node and two workers. Save it as `kind-config.yaml` before creating a **new** cluster:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: rag-advanced
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

### 4. Create a Kind Cluster (Reference Only)

> **Do not run this if `rag-advanced` already exists.** This is the standard creation command for a new cluster using the configuration above.

```powershell
kind create cluster --config kind-config.yaml --image kindest/node:v1.32.2
```

Check the clusters:

```powershell
kind get clusters
```

### 5. Configure `kubectl` Context

Select the existing advanced cluster:

```powershell
kubectl config use-context kind-rag-advanced
```

Show the current context:

```powershell
kubectl config current-context
```

List all available contexts:

```powershell
kubectl config get-contexts
```

### 6. Verify Cluster Health

```powershell
kubectl cluster-info
kubectl version
kubectl get nodes
kubectl get nodes -o wide
```

Expected advanced-cluster nodes:
- `rag-advanced-control-plane`
- `rag-advanced-worker`
- `rag-advanced-worker2`

The nodes should report `Ready` when healthy.

### 7. Create Project Namespaces

These are the project namespaces used in the advanced cluster:

```powershell
kubectl create namespace frontend
kubectl create namespace backend
kubectl create namespace database
kubectl create namespace fault-lab
kubectl create namespace demo
```

If a namespace already exists, Kubernetes reports `AlreadyExists`; that does not mean the namespace is broken.

List namespaces:

```powershell
kubectl get namespaces
kubectl get ns
```

### 8. View Pods and Where They Are Running

```powershell
kubectl get pods -A
kubectl get pods -A -o wide
```

View pods in each project namespace:

```powershell
kubectl get pods -n frontend -o wide
kubectl get pods -n backend -o wide
kubectl get pods -n database -o wide
kubectl get pods -n fault-lab -o wide
kubectl get pods -n demo -o wide
```

Show each pod's namespace, name, node, and phase:

```powershell
kubectl get pods -A -o custom-columns="NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,STATUS:.status.phase"
```

### 9. View Workload Controllers

```powershell
kubectl get deployments -A
kubectl get statefulsets -A
kubectl get daemonsets -A
kubectl get replicasets -A
kubectl get jobs -A
kubectl get cronjobs -A
```

Inspect a particular Deployment or StatefulSet:

```powershell
kubectl describe deployment <deployment-name> -n <namespace>
kubectl describe statefulset <statefulset-name> -n <namespace>
```

### 10. View Services and Networking

```powershell
kubectl get services -A
kubectl get svc -A
kubectl get endpoints -A
kubectl get ingress -A
```

Inspect a Service:

```powershell
kubectl describe service <service-name> -n <namespace>
```

### 11. View Storage Resources

```powershell
kubectl get pvc -A
kubectl get pv
kubectl get storageclass
```

Inspect a PVC:

```powershell
kubectl describe pvc <pvc-name> -n <namespace>
```

### 12. Inspect Pod Status, Events, and Logs

```powershell
kubectl describe pods -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Read a pod's logs:

```powershell
kubectl logs <pod-name> -n <namespace> --tail=100
```

Read logs from the previous crashed container:

```powershell
kubectl logs <pod-name> -n <namespace> --previous --tail=100
```

Follow logs continuously:

```powershell
kubectl logs -f <pod-name> -n <namespace>
```

### 13. Fault-Testing Workloads in `fault-lab`

The project `fault-lab` namespace has been used for these intentional failure scenarios:

| Pod | Intended Scenario |
| :--- | :--- |
| `crashloop-demo` | Container exits and enters `CrashLoopBackOff` |
| `imagepull-demo` | Invalid/unavailable image causes `ImagePullBackOff` |
| `oomkill-demo` | Memory limit test can cause `OOMKilled` |

Inspect them:

```powershell
kubectl get pods -n fault-lab -o wide
kubectl describe pods -n fault-lab
kubectl get events -n fault-lab --sort-by=.lastTimestamp
```

Read logs:

```powershell
kubectl logs crashloop-demo -n fault-lab --tail=100
kubectl logs oomkill-demo -n fault-lab --previous --tail=100
```

These are diagnostic commands. They do not create or repair the fault-test pods.

### 14. Load a Locally Built Application Image into Kind

Example used for the FastAPI image:

```powershell
docker build -t sample-fastapi:v1 .
kind load docker-image sample-fastapi:v1 --name rag-advanced
```

Check that the image is present in the Kind node containers (optional):

```powershell
docker exec rag-advanced-worker crictl images
```

### 15. Inspect Kubernetes System Pods

```powershell
kubectl get pods -n kube-system -o wide
kubectl get pods -A -o wide
```

The `kube-system` namespace contains Kubernetes system workloads, such as CoreDNS and `kube-proxy`.

### 16. Useful Docker and Kind Diagnostics

```powershell
docker ps -a
docker info
kind get clusters
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

If an existing Kind node container is stopped, inspect it first:

```powershell
docker ps -a --filter "name=rag-advanced"
```

Only if you have confirmed the intended node container is stopped, start it with:

```powershell
docker start <existing-node-container-name>
```

Do not use `kind start cluster`; that is not a valid Kind command.

### 17. One-Shot Cluster Overview

Run this block to print the main cluster information:

```powershell
kubectl config use-context kind-rag-advanced

Write-Host "`n========== CLUSTER INFO ==========" -ForegroundColor Cyan
kubectl cluster-info

Write-Host "`n========== NODES ==========" -ForegroundColor Cyan
kubectl get nodes -o wide

Write-Host "`n========== NAMESPACES ==========" -ForegroundColor Cyan
kubectl get namespaces

Write-Host "`n========== ALL PODS ==========" -ForegroundColor Cyan
kubectl get pods -A -o wide

Write-Host "`n========== DEPLOYMENTS ==========" -ForegroundColor Cyan
kubectl get deployments -A

Write-Host "`n========== STATEFULSETS ==========" -ForegroundColor Cyan
kubectl get statefulsets -A

Write-Host "`n========== SERVICES ==========" -ForegroundColor Cyan
kubectl get services -A

Write-Host "`n========== STORAGE ==========" -ForegroundColor Cyan
kubectl get pvc -A
kubectl get pv

Write-Host "`n========== RECENT EVENTS ==========" -ForegroundColor Cyan
kubectl get events -A --sort-by=.lastTimestamp
```

### 18. Quick Command Glossary

| Command | Purpose |
| :--- | :--- |
| `docker info` | Checks Docker engine |
| `docker ps -a` | Lists Docker containers |
| `kind get clusters` | Lists Kind clusters |
| `kubectl config current-context` | Shows selected Kubernetes context |
| `kubectl cluster-info` | Shows cluster endpoint information |
| `kubectl get nodes -o wide` | Lists nodes and their details |
| `kubectl get namespaces` | Lists namespaces |
| `kubectl get pods -A -o wide` | Lists pods across all namespaces |
| `kubectl get events -A` | Lists cluster events |
| `kubectl describe pod ...` | Shows detailed pod information |
| `kubectl logs ...` | Reads container logs |

### Important Cluster Notes

1. The advanced cluster is `rag-advanced`; its `kubectl` context is `kind-rag-advanced`.
2. The advanced cluster has one control-plane node and two worker nodes.
3. `rag-cluster` is a separate older cluster. Do not confuse its node container with the advanced cluster.
4. `kubectl get ...` commands inspect resources. `kubectl create ...` commands create resources.
5. Do not run `kind delete cluster`, `kubectl delete`, or recreate commands unless you intentionally want to remove or replace resources.

---

## SRE User Interface

The web interface provides an interactive operational cockpit:
- **Copilot Chat (Ask Query):** Streaming responses with complete 9-part RCA breakdown.
- **Cluster Explorer & Workloads:** Namespace topologies, live pod statuses, restart counts, and deployment rollout states.
- **Knowledge Base & Retrieval Lab:** Inspect indexed runbooks, Qdrant vector chunks, and live cluster diagnostics side-by-side.
- **Human-in-the-Loop Approval:** Approval gate for Text2SQL queries against the incident database.

### Ask Query — 9-Part Root Cause Analysis
![Ask Query RCA View](./assets/WhatsApp%20Image%202026-12-06%20at%2010.40.02%20AM.jpeg)

### Cluster Explorer
![Cluster Explorer View](./assets/WhatsApp%20Image%202026-12-06%20at%2010.40.03%20AM%20(2).jpeg)

### Pods & Workloads
![Pods and Workloads View](./assets/WhatsApp%20Image%202026-12-06%20at%2010.40.03%20AM%20(1).jpeg)

### Deployments
![Deployments View](./assets/WhatsApp%20Image%202026-12-06%20at%2010.40.03%20AM.jpeg)

### Knowledge Base
![Knowledge Base View](./assets/WhatsApp%20Image%202026-12-06%20at%2010.40.04%20AM.jpeg)

---

## Project Origin & Acknowledgements

This project builds upon the foundational Advanced RAG and Kubernetes SRE Copilot implementation originally developed in:

**Original Repository:** [Kubernetes Advanced RAG — Atharv](https://github.com/WAtharv/Kubernetes-Advanced-rag-)

The original repository established the core RAG foundation, including document ingestion, hybrid retrieval, knowledge-base integration, and Text2SQL capabilities.

This repository was created as a continuation of that foundation, with further development and enhancements to the Kubernetes SRE Copilot, including live cluster diagnostics, operational data integration, advanced reasoning workflows, and an expanded application architecture.

Credit and acknowledgement to the original repository and its foundational implementation.
