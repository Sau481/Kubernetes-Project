# Kubernetes SRE Copilot & Enterprise Advanced RAG
## Consolidated Master Project Report & Technical Reference

---

## 1. Executive Summary & Problem Statement

### 1.1 The Challenge
Modern Kubernetes production environments generate immense volumes of distributed, heterogeneous telemetry: pod container statuses, exit codes, Kubelet events, crash logs (`--previous`), and node conditions. During high-severity outages (SEV1/SEV2), site reliability engineers (SREs) face three critical bottlenecks:
1. **Information Fragmentation:** Live cluster state is in the Kubernetes API, historical postmortems and incident records are in relational databases (PostgreSQL), and architectural runbooks are scattered across documentation repositories.
2. **LLM Hallucination & Token Ceiling:** Standard generative AI chatbots hallucinate root causes, invent cluster resources, or breach free-tier token rate limits (e.g., Groq 7,000 ITPM) during large multi-namespace log dumps.
3. **Lack of Operational Safety:** Autonomous AI agents mutating cluster state without human oversight introduce massive operational risk.

### 1.2 The Solution
The **Kubernetes SRE Copilot** is a production-grade, multi-agent AI system built on **LangGraph**, **FastAPI**, **Qdrant**, and **PostgreSQL**. It delivers:
- **Prioritized Multi-Source Retrieval:** Seamlessly unifies live Kubernetes cluster inspection (read-only), historical PostgreSQL incident tracking, and hybrid vector search (Dense BGE-Small + Sparse BM25) over curated SRE runbooks.
- **Deterministic No-LLM & With-LLM Dual Modes:** Generates either structured, evidence-based reports with **zero model calls** (100% offline-safe) or synthesizes enterprise-grade **9-part Root Cause Analyses (RCA)**.
- **9-Layer Security & Safety Guardrails:** Strict inbound sanitization (PII redaction, prompt injection defense, policy compliance) and outbound validation (secret egress filtering, destructive command detection).
- **Human-in-the-Loop Text2SQL:** Introspects operations database schemas, drafts read-only SQL queries with cryptographic hash integrity, and requires human approval before execution.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    User([SRE / Cluster Operator]) --> InGuard[9-Layer Inbound Guardrails]
    InGuard --> CacheCheck{Exact & Semantic Cache}
    
    CacheCheck -- "Cache Hit" --> CachedResp([Cached Response])
    CacheCheck -- "Cache Miss" --> Router{Query Intent Router}

    Router -- "Live K8s / Runbooks / Hybrid" --> RetrieveNode[Retrieve & Diagnose Node]
    Router -- "Analytical SQL Questions" --> Text2SQL[Text2SQL Generator]
    Router -- "Cache Performance Stats" --> DirectCache[Direct Cache Inspection]

    subgraph MultiSourceData ["Multi-Source Data Retrieval Layer"]
        K8sAPI[("Live Kubernetes API<br/>Pods, Nodes, Events, Previous Logs")]
        PostgresOps[("PostgreSQL Operations DB<br/>Incidents, History, Postmortems")]
        QdrantDB[("Qdrant Hybrid Vector Store<br/>Dense BGE + Local BM25")]
        DocReg[("Application Document Storage<br/>DocumentRegistry & Metadata")]
    end

    RetrieveNode --> MultiSourceData
    MultiSourceData --> DiagnosticChunks[Prioritized Evidence Chunks]
    
    DiagnosticChunks --> CRAG{CRAG Corrective Grader}
    CRAG -- "Authoritative Telemetry" --> GenNode[Generate Node]
    CRAG -- "Weak Match" --> QueryRewrite[Query Rewriter]
    QueryRewrite --> RetrieveNode

    Text2SQL --> ApprovalGate{Human Approval Gate<br/>LangGraph Interrupt}
    ApprovalGate -- "Approved" --> SQLExec[Read-Only DB Execution] --> GenNode
    ApprovalGate -- "Rejected" --> RejectedResp([Rejection Notice])

    DirectCache --> Finalize[Finalize & Cache Write]

    GenNode --> ModeCheck{Answer Mode}
    ModeCheck -- "Without LLM" --> ExtractiveEngine[Deterministic Extractive Engine]
    ModeCheck -- "With LLM" --> LLMSynthesis[Qwen/Qwen3.8-27b Synthesis]
    
    LLMSynthesis --> SelfRAG{Self-RAG Groundedness Check}
    SelfRAG -- "Grounded" --> OutGuard[Outbound Guardrails & Secret Filter]
    SelfRAG -- "Hallucinated Claims" --> GenNode
    
    ExtractiveEngine --> OutGuard
    OutGuard --> Finalize --> FinalAnswer([Structured SRE RCA / Telemetry Report])
```

---

## 3. Core Subsystems & Components

### 3.1 Live Kubernetes Telemetry (Read-Only)
- **Pod & Container Inspection:** Extracts phase (`Running`, `Pending`, `Failed`), container waiting/terminated states, restart counts, and exact exit codes (Exit 137 OOMKilled, Exit 1 General Error, Exit 255).
- **Resource Allocations:** Inspects CPU and memory limits/requests directly against pod specifications to identify resource starvation.
- **Kubelet Event Parsing:** Captures chronological Warning and Normal events (`BackOff`, `FailedScheduling`, `Unhealthy`, `Killing`) with counts and timestamps.
- **Previous Log Extraction:** Automatically retrieves crashed container logs via `kubectl logs --previous` (tail-bounded to 1,500 characters to prevent token bloat).
- **Cluster-Wide Audits:** Scans across all namespaces for degraded workloads without arbitrary pod substitution.

### 3.2 Relational Operations Database (PostgreSQL)
- **Schema & Migrations:** Managed with Alembic (`alembic/versions/`).
- **`incidents` Table:** Tracks incident ID, severity (`SEV1`–`SEV4`), affected service, workload, root-cause category, troubleshooting actions, start/resolved timestamps, and customer impact.
- **`clusters` Table:** Records cluster version, provider, region, and node capacity.
- **Connection Pooling & Checkpointing:** Uses `psycopg_pool.ConnectionPool` with automatic reconnection resilience and LangGraph `PostgresSaver` schema state management.

### 3.3 Hybrid Vector Store & Ingestion (Qdrant & FastEmbed)
- **Dense Vector Search:** FastEmbed `BAAI/bge-small-en-v1.5` generating 384-dimensional embeddings on CPU.
- **Sparse Vector Search:** Pure-Python BM25 with Porter2 stemming for exact keyword, flag, and exit-code matching.
- **Fusion Modes:**
  - *Weighted Fusion:* Combines dense and sparse scores via tunable weights.
  - *Reciprocal Rank Fusion (RRF):* Combines ranks using $Score = \sum \frac{1}{60 + \text{Rank}}$.
- **Cross-Encoder Reranking:** `Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder reranks top candidate chunks with sigmoid-calibrated scores.

### 3.4 Multi-Tier Caching System
- **Exact Cache:** SHA-256 hash lookup of normalized questions for $O(1)$ response time.
- **Semantic Cache:** Cosine distance lookup over question embeddings (threshold $\ge 0.92$).
- **Direct Subsystem Inspection:** Immediate metrics reporting for hit rate, active entries, evictions, and memory status.

---

## 4. 9-Layer Security & Guardrails Pipeline

| Layer | Type | Target | Enforcement Action |
| :--- | :--- | :--- | :--- |
| **1. Shape** | Inbound | Question length & emptiness | Blocks empty inputs or queries exceeding 4,000 characters |
| **2. PII Redaction** | Inbound | Emails, IPs, phone numbers | Redacts personal data before vector search or LLM prompts |
| **3. Secret Request**| Inbound | Private keys, tokens, passwords| Blocks prompts attempting to retrieve credentials or secrets |
| **4. Injection** | Inbound | Jailbreaks & prompt hacking | Blocks system override attempts and adversarial roleplay |
| **5. Intent** | Inbound | System policy compliance | Verifies query is aligned with Kubernetes SRE operations |
| **6. Scope** | Inbound | Kubernetes domain relevance | Rejects queries outside platform scope (e.g., weather, stocks) |
| **7. Destructive** | Outbound| Dangerous mutations | Annotates/flags `rm -rf`, `kubectl delete --all`, dropping tables |
| **8. Secret Egress**| Outbound| AWS keys, bearer tokens | Scans response text and redacts accidentally surfaced credentials |
| **9. Grounding** | Outbound| Output safety review | Verifies output factual grounding against retrieved context |

---

## 5. Dual Operational Modes: "With LLM" vs. "Without LLM"

### 5.1 "With LLM" Mode (9-Part SRE RCA Pipeline)
When an LLM is active (`qwen/qwen3.8-27b` via Groq or Ollama), the copilot synthesizes a comprehensive enterprise Root Cause Analysis:
1. `### Incident Summary` — Workload name, namespace, severity, and current state.
2. `### Current Status` — Container status, restart count, node allocation, IP.
3. `### What Is Happening?` — Clear technical narrative of the observed failure.
4. `### Root Cause` — Evidence-backed findings from exit codes, events, and crash logs.
5. `### Expected vs Actual Behaviour` — Specific contrast between expected and observed state.
6. `### Impact Analysis` — Blast radius, dependent services, endpoints, customer impact.
7. `### Recommended Resolution` — Actionable, copy-paste remediation commands and manifest diffs.
8. `### Verification` — Exact `kubectl` and health check commands to verify recovery.
9. `### Related Knowledge` — Referenced runbooks, troubleshooting docs, and past incident records.

### 5.2 "Without LLM" Mode (100% Deterministic Evidence Synthesis)
When the user toggles **Without LLM** (or in air-gapped environments without API keys):
- **Zero LLM Guarantee:** Absolutely no calls are made to Groq, Ollama, Gemini, or external APIs.
- **Relevant Passage Filtering:** Lexical overlap and score thresholds discard irrelevant runbooks.
- **Direct Live Telemetry:** Presents pod health, container exit codes, Kubelet events, and previous logs in clean Markdown tables and code blocks.
- **PostgreSQL Records:** Directly extracts structured incident records (root cause, remediation steps, timestamps).
- **Document Metadata:** Direct inspection of the `DocumentRegistry` (titles, paths, chunk counts).
- **Confirmed vs. Unavailable Findings:** Explicitly separates verified telemetry from unobserved metrics.
- **Graceful Fallback:** If no data matches, explains what specific information is missing instead of displaying unrelated documentation.

---

## 6. Master Catalogue of Cluster Queries & Test Suite

The unified test suite in `tests/test_cluster_queries.py` contains **31 comprehensive test methods** (100% pass rate):

| Test Domain | Example Tested Query | Verified Behavior |
| :--- | :--- | :--- |
| **Pod Crash & BackOff** | `"Why is crashloop-demo pod failing in fault-lab namespace?"` | Detects exit code 1, extracts previous logs, enforces 9-part RCA |
| **OOMKilled & Limits** | `"Why did oomkill-demo terminate with exit code 137 in fault-lab?"` | Detects exit code 137, identifies memory limit breach (50Mi) |
| **Image & Registry** | `"Why is imagepull-demo stuck in ImagePullBackOff or ErrImagePull?"` | Identifies invalid tag / missing registry repository |
| **Cluster-Wide Scan** | `"What pods are in CrashLoopBackOff across the cluster?"` | Scans all namespaces without substituting unrelated pods |
| **Multi-Pod Logs** | `"Show the previous logs of all failed containers across namespaces"` | Extracts `--previous` logs across 7 namespaces within token budget |
| **Node Infrastructure** | `"Check node status and verify if all worker nodes are Ready"` | Evaluates readiness, MemoryPressure, DiskPressure, allocatable CPU |
| **Deployment Rollout** | `"Why is the backend deployment failing to progress its replica count?"` | Checks desired vs available replicas and Progressing condition |
| **Service Endpoints** | `"Inspect postgres service in database namespace and verify endpoints"` | Validates ClusterIP, selector match, and port configuration |
| **Historical Incidents**| `"What was the root cause and troubleshooting action for incident #46?"` | Retrieves incident #46 from PostgreSQL with exact resolution steps |
| **Text2SQL Analytics** | `"How many sev1 incidents occurred in the last 30 days?"` | Generates validated read-only SQL with human approval gate |
| **Cache Performance** | `"What is the cache status and hit rate?"` | Returns in-process LRU cache metrics directly without LLM/DB overhead |
| **Qdrant Runbooks** | `"How do I configure memory limits in kubernetes?"` | Retrieves `reserve-compute-resources.md` and quotes manifest YAML |
| **Document Metadata** | `"Show document metadata for reserve-compute-resources"` | Retrieves record from application storage registry (`registry.json`) |
| **No LLM Mode Safety** | Any query with `use_llm=False` | Verified via mock assertions that `complete()` is never called |
| **Rate Limit Fallback**| Queries during 413/429 Groq rate limits | Direct fallback synthesis from telemetry chunks without crashing |

---

## 7. Deployment, Local Setup & Operations Guide

### 7.1 Prerequisites
- Python 3.11 or 3.12 with virtual environment (`venv`)
- Docker Desktop with Kubernetes enabled, or **Kind** (Kubernetes in Docker)
- Local PostgreSQL instance or Kind cluster pod

### 7.2 Kind Local Cluster Setup
```powershell
# 1. Forward PostgreSQL port from the database namespace
kubectl port-forward -n database svc/postgres 5432:5432

# 2. Verify cluster nodes and workloads
kubectl get nodes
kubectl get pods -n fault-lab
kubectl get pods -n database
```

### 7.3 Environment Configuration (`.env`)
```ini
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
LLM_MODEL=qwen/qwen3.8-27b
KUBERNETES_ENABLED=true
POSTGRES_USER=sreadmin
POSTGRES_PASSWORD=ChangeMe_2026_Strong!
POSTGRES_DB=sre_copilot
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
CHECKPOINT_BACKEND=postgres
RETRIEVAL_BACKEND=hybrid
VECTOR_STORE_DIR=data/qdrant
```

### 7.4 Running the Application
```powershell
# Run the FastAPI server + Web UI
.\venv\Scripts\python.exe -m uvicorn advanced_rag.api.main:app --host 127.0.0.1 --port 8000

# Access UI and Documentation
# SRE Dashboard:      http://127.0.0.1:8000/
# OpenAPI Swagger:    http://127.0.0.1:8000/docs
```

### 7.5 Executing the Automated Test Suite
```powershell
.\venv\Scripts\python.exe -m pytest tests/test_cluster_queries.py -v
```

---

## 8. SRE Technical Deep-Dive & Interview Notes

### Why LangGraph instead of a standard sequential pipeline?
Standard linear chains cannot handle multi-turn operational loops. LangGraph models the SRE workflow as a state machine where:
- Corrective RAG (CRAG) can loop back and rewrite queries if initial retrieval relevance is low.
- Self-RAG can critique drafts for hallucinations and trigger regeneration.
- The Text2SQL branch can pause (`interrupt()`) state at a human approval checkpoint and safely resume via checkpointer state persistence.

### How are Groq Free-Tier Rate Limits Handled?
Groq's free tier has strict boundaries (7,000 Input Tokens Per Minute and 1,000 Output Tokens Per Minute for large models). We enforce:
1. **Live Telemetry Bounding:** Container logs are bounded to 1,500 characters, and diagnostic contexts are capped to 9,000 characters before LLM prompting.
2. **Cluster Scan Qdrant Bypass:** Multi-namespace scans bypass vector search to prevent context inflation.
3. **Diagnostic Fallback Synthesis:** If Groq returns HTTP 413 or 429, `build_diagnostic_fallback_answer()` immediately formats a structured diagnostic report from collected telemetry chunks instead of returning an error.

### Why Hybrid Search (Dense + Sparse)?
Vector search alone struggles with exact Kubernetes identifiers (`cgroup`, `exit code 137`, `kube-system`). Keyword BM25 alone fails on conceptual user queries (`"why did my app run out of RAM?"`). Combining dense semantic vectors with BM25 keyword matching via Reciprocal Rank Fusion ensures both conceptual and exact technical queries retrieve authoritative runbooks.

---

*Report Version: 1.0.0-PROD | Status: Verified & Operational | Workspace: `Kubernetes-Advanced-rag-`*

