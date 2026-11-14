# SRE Copilot - Backend

This directory houses the backend engine for the Kubernetes SRE Copilot.

## Architecture

The backend is built with FastAPI, LangGraph, Qdrant, PostgreSQL, and the official Kubernetes Python Client:

```
backend/
├── src/advanced_rag/
│   ├── api/             # FastAPI routers: /ask, /k8s, /incidents, /history, /approve
│   ├── graph/           # LangGraph state machine: nodes, router, CRAG, Self-RAG, checkpointer
│   ├── k8s/             # Kubernetes client, deep pod diagnostics, and cluster sync
│   ├── db/              # PostgreSQL SQLAlchemy models, session pooling, and query tracker
│   ├── retrieval/       # Hybrid search (dense + BM25 sparse) & cross-encoder reranking
│   ├── llm/             # Groq LPU inference, structured prompts, JSON repair
│   ├── guardrails/      # 9-layer input and output safety checks
│   ├── text2sql/        # Read-only SQL query generation and human-approval safeguards
│   ├── cache/           # Semantic answer cache & intent cache
│   └── evaluation/      # Ragas and offline evaluation harnesses
├── main.py              # Server entry point
├── requirements.txt     # Python package requirements
└── Dockerfile           # Backend container image build
```

## Core Workflows

1. **Live Kubernetes Diagnostics (`src/advanced_rag/k8s/`)**:
   * Inspects live pods, container states, restart counts, termination exit codes, and event streams.
   * Fetches current logs and `--previous` crashed container logs.
   * Safely operates in read-only mode.

2. **Structured SRE Database (`src/advanced_rag/db/`)**:
   * Synchronizes cluster state and active incidents (`sev1`/`sev2`) to local PostgreSQL.
   * Tracks user query history and links queries to relevant incident records.

3. **Hybrid RAG Pipeline (`src/advanced_rag/graph/`)**:
   * Merges live telemetry evidence with internal Qdrant runbooks.
   * Evaluates context sufficiency via Corrective RAG (CRAG).
   * Verifies factual claims and inline citations via Self-RAG reflection.
   * Outputs structured 9-section root cause analyses.

## Running the Backend

From the repository root:
```powershell
uvicorn advanced_rag.api.main:app --host 127.0.0.1 --port 8000
```
Or directly from the `backend/` folder:
```powershell
python backend/main.py
```
API Documentation is available at `http://127.0.0.1:8000/docs`.

