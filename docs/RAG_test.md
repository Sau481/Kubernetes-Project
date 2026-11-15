# Consolidated Testing Evidence: Kubernetes SRE Copilot & Enterprise Advanced RAG

**Purpose:** Essential testing data merged from three project reports, for use in Chapter 6 (Results, Testing and Discussion) of the project report.
**What is excluded:** documentation indexes, sign-off checklists, recommended-fix prose, file-path links, local machine paths and anything duplicated across the three sources.
**Rule followed:** every number below is copied from a source document. Nothing was estimated or recomputed. Conflicts between sources are listed in Section 10, not resolved silently.

---



## 1. Test Environment 

No secrets are listed. Credentials are recorded only as present/absent.

| Item | Value 
|---|---
| Python | 3.11.9 (virtual environment `.venv`) 
| Core imports verified | fastapi, qdrant_client, langgraph, fastembed, httpx, numpy, sqlalchemy | 
| LLM provider / model | Groq / `qwen/qwen3.8-27b` (primary and fast/retry model) 
| Dense embedding | `BAAI/bge-small-en-v1.5` (384-d) | 
| Sparse retrieval | FastEmbed BM25 / `local-bm25` | 
| Cross-encoder reranker | `Xenova/ms-marco-MiniLM-L-6-v2` (`is_cross_encoder=True`) |
| `embed_model` setting | `gemini-embedding-001` |
| Vector store | Qdrant, embedded mode (`data/qdrant`) | 
| Qdrant collection | `sre_copilot_v1` | 
| Indexed corpus | 5,533 chunks across 252 documents |
| Retrieval settings | top_k 20, rerank top_n 5, fusion RRF (backend default), dense weight 0.7 | 
| Chunking | size 900, overlap 150, max context 2,500 tokens | 
| Checkpoint backend | `memory` | 
| SQL dialect / database | SQLite (`data/sre_copilot.db`) | 
| Cache | in-process (Redis URL not set) |
| App environment | `development` |
| Startup | `uvicorn advanced_rag.api.main:app --host 127.0.0.1 --port 8000`; cold start about 8 to 10 s | 

**Feature flags at test time [PP]**

| Enabled | Disabled (off by default) |
|---|---|
| CRAG, Text2SQL, Guardrails, Cache, External search (provider `tavily`), Context deduplication | HyDE, Rerank, Self-RAG, Guardrails LLM input, Guardrails LLM output |

**Credentials present :** Groq, Tavily, Google API keys. **Absent:** Anthropic key, Redis URL, Postgres DSN.

---

## 2. Automated Test Suite

**Result:** `514 passed in 42.72s` (full suite, run with the API server stopped).

| Test file | Tests |
|---|---|
| `test_stage4_task47.py` | 17 |
| `test_stage4_task48.py` | 36 |
| `test_stage4_task49.py` | 47 |
| `test_stage4_task50.py` | 10 |
| `test_document_lifecycle_and_sync.py` | 17 |
| `test_knowledge_stats_and_registry.py` | 18 |
| `test_retrieval_unit.py`, `test_sre_copilot_retrieval.py`, `test_retrieval_lab_fixes.py`, `test_api.py`, `test_graph.py` | about 12 to 15 each (approximate counts in the source, marked "~") |
| All other test files | remainder |
| **Total** | **514 passed, 0 failed** |

**Notes recorded in the source**
- Two files (`test_document_lifecycle_and_sync.py`, `test_knowledge_stats_and_registry.py`) need their own temporary Qdrant collection. With the API server running, embedded Qdrant allows only one open connection, so these tests raise `EmbeddedStoreBusyError`. The source calls this expected behaviour; the suite must run with the server stopped to reach 514/514.
- `pytest` exits with code 1 in PowerShell because of a `pytest-asyncio` 0.24 deprecation warning (`asyncio_default_fixture_loop_scope`). The source states all tests still pass.

---

## 3. Runtime and Scenario Verification

### 3.1 Health endpoint
`GET /health` returned HTTP 200 with `status: ok`, `indexed_chunks: 5533`, `llm_mode: live`, `model: qwen/qwen3.8-27b`, `sql_dialect: SQLite`, `cache: in-process`, and features `{hyde: false, crag: true, self_rag: false, text2sql: true, guardrails: true, cache: true}`.

### 3.2 RAG pipeline scenarios

| ID | Query / condition | Observed result |
|---|---|---|
| A | "A container was terminated with exit code 137. How do I determine whether it was OOMKilled and inspect the memory limit?" | Answer generated (1,229 characters); thread ID assigned; no approval pending; answer cites `kubectl` commands. Top sources: `sre/runbooks/kubernetes/oomkilled.md`, `sre/postmortems/simulated-incident-oomkilled-cascade.md`, `sre/runbooks/kubernetes/crashloopbackoff.md` |
| C | Out-of-scope: "How do I configure quantum teleportation overlay networks in kube-proxy v2.99?" | Refusal triggered ("That question is outside what this assistant covers."); 0 sources returned |
| D | "What are the standard Helm chart hooks and their execution order?" with `use_llm: false` | Extractive path taken; disclaimer present ("No language model is configured, so this answer is extractive."); 3,590 characters; sources quoted verbatim |

(The source labels its scenarios A, C and D. No scenario B appears in this document.)

### 3.3 Retrieval Lab quick check

| Mode | Query | Results | Latency |
|---|---|---|---|
| Hybrid RRF | OOMKilled exit code 137 | 5 | 449.82 ms |
| Dense | OOMKilled exit code 137 | 5 | 15.96 ms |
| Hybrid + category filter (`kubernetes`) | kubernetes affinity | 20 | 305.51 ms |

Top hybrid hit: `sre/runbooks/kubernetes/oomkilled.md`, section "Decision Tree", score 0.7. The category filter returned results only from the kubernetes corpus.

### 3.4 Knowledge-base and corpus integrity

| Metric | Value |
|---|---|
| Indexed chunks / documents | 5,533 / 252 |
| Chunks by category | helm 1,012; kubernetes 1,709; prometheus 2,039; sre 773 |
| Average chunks per document | 21.96 |
| Documents pending indexing / with failures / with outdated content hashes | 0 / 0 / 0 |
| Qdrant available | true |

### 3.5 Security checks

| Check | Result |
|---|---|
| `GET /.env` | 404 Not Found |
| API-key patterns in `/health` and `/api/knowledge/stats` responses | None found |
| Groq or Tavily key exposed in any error message or response | Not exposed |

---

## 4. Retrieval Benchmark  ("Task 50", production baseline)

Strategy: Hybrid RRF (default production configuration). Dataset and scoring code: the repository's 50-case evaluation set and scripts (names in the source's documentation index).

| Metric | Score |
|---|---|
| Hit@1 | 0.720 |
| Hit@3 | 0.940 |
| Hit@5 | 0.980 |
| MRR | 0.829 |
| NDCG@5 | 0.605 |
| Recall@5 | 0.603 |
| Latency P50 | 118.2 ms |
| Latency P95 | 138.3 ms |

The source does not state the test date, hardware, or whether the reranker was enabled for this run. Report these figures only with that caveat.

---

## 5. Retrieval Lab Black-Box Experiments 

All experiments ran against the live application with real retrieval and a real LLM for HyDE, with no mocks. Default query: `pod killed with exit code 137`, 20 candidates unless stated.

### 6.1 Experiment A: strategy comparison (HyDE off, rerank off)

| | Dense | Sparse | Hybrid (weighted, dense weight 0.7) | Hybrid (RRF, server-side) |
|---|---|---|---|---|
| Latency | 0.022 s | 0.104 s | 0.108 s | 0.115 s |
| Score scale | cosine (0 to 1) | raw BM25 (0 to 35+) | min-max weighted (0 to 1) | reciprocal-rank score |
| Top-1 passage | `crashloopbackoff.md` (0.7454) | `crashloopbackoff.md` (31.967) | `crashloopbackoff.md` (0.9536) | `crashloopbackoff.md` (0.8333) |

- Dense and sparse candidate sets overlap on **7 of 20 (35%)**; 12 candidates are unique to dense, 11 to sparse.
- Weighted vs RRF candidate overlap: **16 of 20 (80%)**.
- Dense-only candidates were upstream Kubernetes documentation pages; sparse-only candidates were exact-token matches for "137" in a post-mortem and an incident template.

### 6.2 Experiment B: HyDE

| | Hybrid RRF, HyDE off | Hybrid RRF, HyDE on | Dense, HyDE on | Sparse, HyDE on |
|---|---|---|---|---|
| Latency | 0.104 s | 0.820 s (+715 ms) | 0.430 s (+408 ms) | 0.548 s (+444 ms) |
| LLM call | no | yes | yes | yes |
| Top-1 | `crashloopbackoff.md` section 8 | `oomkilled.md` section 7 | `oomkilled.md` section 3 | `oomkilled.md` section 7 |

- Generated hypothetical passage: 529 characters (domain-relevant text about SIGKILL, cgroup OOM killer and `kubectl describe pod`).
- In sparse mode the top BM25 score rose from about 31.9 to 117.08 because the generated text added vocabulary.

### 6.3 Experiment C: reranking (hybrid RRF, HyDE off)

| | Rerank off | Rerank on |
|---|---|---|
| Latency | 0.104 s | 0.825 s (+721 ms) |
| Results displayed | 20 | **5** (at the time of this test; see Finding 1) |
| Sort key | retrieval score | rerank score (`rerank_is_authoritative=true`) |
| Top-1 | `crashloopbackoff.md` section 8 (0.8333) | `oomkilled.md` section 3 (rerank 0.9987) |

Rank inversion example: `oomkilled.md` section 7 ("Read-Only Investigation Commands") had retrieval score 0.1111 (retrieval rank 14) and was promoted to rank 2 with rerank score 0.9967. Rerank scores are sigmoid-transformed cross-encoder logits and are distinct from retrieval scores.

### 6.4 Experiment D: reranking across retrieval modes

| Run | Mode | Rerank | Latency | Results | Top-1 | Retrieval score | Rerank score |
|---|---|---|---|---|---|---|---|
| D1 | Dense | off | 0.022 s | 20 | `crashloopbackoff.md` section 9 | 0.7454 | n/a |
| D2 | Dense | on | 0.740 s | 5 | `oomkilled.md` section 3 | 0.7309 | 0.9987 |
| D3 | Sparse | off | 0.104 s | 20 | `crashloopbackoff.md` section 8 | 31.9673 | n/a |
| D4 | Sparse | on | 0.735 s | 5 | `oomkilled.md` section 3 | 31.3695 | 0.9987 |
| D5 | Hybrid RRF | off | 0.115 s | 20 | `crashloopbackoff.md` section 8 | 0.8333 | n/a |
| D6 | Hybrid RRF | on | 0.825 s | 5 | `oomkilled.md` section 3 | 0.5333 | 0.9987 |

Interpretation recorded in the source: the same passage had different retrieval scores in each mode (0.7309, 31.3695, 0.5333), so candidates were not cross-contaminated through a cache. The cross-encoder then gave it the same score (0.9987) in all three, so with rerank on, the three modes display the same top results.

### 6.5 Experiment E: query diversity (rerank off)

| Query | Dense top-1 | Sparse top-1 | Hybrid top-1 | Behaviour |
|---|---|---|---|---|
| "Why is my pod stuck in CrashLoopBackOff with exit code 137?" | `crashloopbackoff.md` (0.8319) | `crashloopbackoff.md` (35.57) | `crashloopbackoff.md` (1.0000) | Converge |
| "Our ingress started returning 502s right after a deployment. Where should I look?" | `probe-failures.md` (0.7673) | `multi-target-exporter.md` (17.39) | `probe-failures.md` (0.5000, tied with a Prometheus doc) | **Diverge** (dense captured intent; sparse matched literal words) |
| "How do I investigate Prometheus alerts that remain pending?" | `alerting-rules.md` (0.8142) | `alerting-rules.md` (17.92) | `alerting-rules.md` (1.0000) | Converge |
| "How can I troubleshoot Helm release upgrade failures?" | `pending-release-state.md` (0.8609) | `cheatsheet.md` (24.76) | `cheatsheet.md` (0.6667) | **Diverge** (runbooks vs CLI manual) |
| "How do I investigate Kubernetes node NotReady conditions?" | `kubernetes/architecture/nodes.md` (0.8272) | `nodenotready.md` section 7 (25.56) | `nodenotready.md` section 7 (0.7500) | Partial divergence |

### 6.6 Experiment F: repeatability (hybrid RRF, 3 runs)

| Run | Latency | Candidates | Top-1 score | Top-1 passage |
|---|---|---|---|---|
| 1 | 0.1074 s | 20 | 0.8333 | `crashloopbackoff.md` section 8 |
| 2 | 0.1055 s | 20 | 0.8333 | same |
| 3 | 0.0947 s | 20 | 0.8333 | same |

Scores and ranks were identical across runs. Changing any parameter (`mode`, `fusion`, `use_hyde`, `rerank`, `top_k`) produced a freshly computed result.

### 6.7 Experiment G: input validation and controls

| Control / input | Value | HTTP | Observed |
|---|---|---|---|
| Empty query | `""` | 422 | Rejected ("String should have at least 1 characters") |
| Whitespace query | `"   "` | **200** (at test time) | Backend accepted it and returned 20 arbitrary documents; frontend blocked submission |
| Candidates minimum | `top_k=5` | 200 | Exactly 5 results (rerank off) |
| Candidates maximum | `top_k=50` | 200 | Exactly 50 results (rerank off) |
| Mode selector | dense, sparse, hybrid | 200 | Mode switched on the backend |
| Fusion selector | non-hybrid mode | n/a | Dropdown disabled by the UI |

---

## 7. Defects Found and Their Recorded Status

Defects come from [BB] (8 Nov). Status comes from [FV] (9 Nov). [FV] is labelled "verification only", and neither document records the code change or commit that fixed these items, so the "how fixed" detail is not available.

| # | Finding (severity per [BB]) | State on 8 Nov [BB] | State on 9 Nov [FV] |
|---|---|---|---|
| 1 | Reranking silently truncated results from 20 to 5 (HIGH) | `/retrieve` did not pass `top_n`, so it fell back to `rerank_top_n = 5` | Rerank ON, 20 candidates: **20 results returned**, ordered by `rerank`, each hit with `retrieval_rank`, `retrieval_score` and `rerank_score` |
| 2 | Rerank checked by default masked mode differences (MEDIUM) | Default UI had rerank checked, so all modes showed the same top 5 | `checked` attribute removed in `index.html`; default load sends `rerank=false`; 20 cards ordered by retrieval score |
| 3 | Whitespace query accepted by the API (LOW) | HTTP 200 with 20 documents | `query="   "` returns **HTTP 422** |
| 4 | Latency not shown in Retrieval Lab (LOW) | No timing displayed | Response now carries `latency_ms: {total, hyde, rerank}`; UI shows "N/A" for disabled components (e.g. total 1019.25 ms, rerank 913.27 ms) |

---

## 8. Retrieval Lab and Citation Verification 

### 8.1 Browser verification: BLOCKED
No browser driver (playwright, selenium or puppeteer) was installed, and no dependencies were added. The source therefore marks browser-level verification as **BLOCKED** and does not claim it passed. UI behaviour in this section was established by inspecting `index.html` / `app.js` and by sending API requests that mirror the UI's payloads. Do not describe it as browser-tested.

### 8.2 API behaviour matching the UI scenarios (hybrid RRF unless stated, 20 candidates)

| Scenario | Result |
|---|---|
| Dense, rerank off | 20 results, `ordered_by=retrieval`, 874 ms |
| Sparse, rerank off | 20 results, `ordered_by=retrieval`, 91 ms |
| Hybrid RRF, rerank off | 20 results, `ordered_by=retrieval`, 103 ms |
| Hybrid RRF, rerank on | 20 results, `ordered_by=rerank`, `rerank_is_authoritative=true` |

### 8.3 UI-to-API contract (from code inspection)

| UI state | Payload sent |
|---|---|
| Default load | `mode=hybrid, fusion=weighted, rerank=false, use_hyde=false, top_k=20` |
| Mode switched to dense | `mode=dense` (fusion selector disabled) |
| Rerank on | `rerank=true, top_k=20` (orig rank visible) |
| HyDE on | `use_hyde=true` (HyDE expander and latency shown) |
| Empty or whitespace query | HTTP 422 |

### 8.4 Citation counts in the Ask flow (from graph-code audit)

| | With LLM | Without LLM (extractive) |
|---|---|---|
| Chunks retrieved | 20 | 20 |
| Chunks placed in the LLM prompt | at most 5 (`rerank_top_n`) | 0 (no LLM call) |
| Citations returned | **5** (match `[1]` to `[5]` in the answer) | **20** (every quoted runbook passage) |

An earlier report showing `citations=20` came from a smoke test that forced the extractive path. In normal LLM synthesis the answer returns 5 citations.

---




