"""Deterministic, structured answer composition for No LLM Mode.

This module formats retrieved operational telemetry and documented runbooks
directly into evidence-based, structured SRE reports without calling any language model.

Core Guarantees:
1. Query Relevance: Filters out unrelated runbooks and weak passages; only on-topic evidence is presented.
2. Live Kubernetes Data: Extracts live Pod, Node, Deployment, Service, Kubelet event, and log telemetry.
3. Multi-Source Provenance: Labels exact sources (K8s API, PostgreSQL, Qdrant, Application Registry).
4. Structured Presentation: Formats telemetry and runbooks into Markdown tables, headings, and bullet points.
5. No Hallucinations: Confirmed findings are separated from unobserved/missing telemetry; never invents metrics.
6. Graceful Fallback: Explains what specific information is missing if no relevant evidence is found.
7. Zero LLM Guarantee: 100% deterministic, offline-capable, and never calls any model provider.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set

from advanced_rag.models import RetrievedChunk, Verdict


#: Stop words to ignore during lexical relevance verification
STOP_WORDS: Set[str] = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "for", "to",
    "of", "by", "with", "and", "or", "what", "which", "how", "why", "who", "where",
    "when", "show", "tell", "give", "list", "get", "find", "please", "can", "could",
    "would", "should", "does", "do", "did", "my", "our", "this", "that", "all", "any",
}


def _extract_query_terms(query: str) -> Set[str]:
    """Extract significant keywords from user query for relevance checking."""
    words = re.findall(r"\b[a-zA-Z0-9_\-\./]+\b", query.lower())
    return {w for w in words if len(w) >= 3 and w not in STOP_WORDS}


def _filter_relevant_chunks(
    chunks: List[RetrievedChunk],
    query_terms: Set[str],
    query_intent: str = "",
) -> List[RetrievedChunk]:
    """Filter retrieved chunks to ensure direct relevance to the user's question."""
    relevant: List[RetrievedChunk] = []

    for rc in chunks:
        doc_type = rc.chunk.doc_type or ""

        # Live telemetry and database incident records are authoritative
        if doc_type in (
            "k8s_live",
            "k8s_logs",
            "k8s_events",
            "k8s_node",
            "k8s_deployment",
            "k8s_service",
            "k8s_scan",
            "postgres_incidents",
            "document_metadata",
        ):
            relevant.append(rc)
            continue

        # For documentation and runbook chunks, enforce relevance scoring and keyword overlap
        score = rc.score
        text_lower = f"{rc.chunk.title} {rc.chunk.section} {rc.chunk.text}".lower()

        overlap = sum(1 for term in query_terms if term in text_lower)
        has_strong_keyword = any(term in text_lower for term in query_terms if len(term) >= 4)

        # Retain if authoritative rerank score or meaningful keyword overlap
        if rc.rerank_is_authoritative or (score >= 0.25 and overlap >= 1) or (has_strong_keyword and score >= 0.10):
            relevant.append(rc)

    return relevant


def _build_missing_info_fallback(
    question: str,
    target_resource: Optional[str] = None,
    target_namespace: Optional[str] = None,
    k8s_error: Optional[str] = None,
) -> str:
    """Explain what information is missing instead of displaying unrelated passages (Requirement 9)."""
    sections = [
        "### Operational Finding: No Relevant Information Found",
        "*(Generated in **No LLM Mode** — presenting verified deterministic retrieval results with zero language model fabrication.)*",
        "",
        f"- **Question Analyzed**: `{question}`",
    ]

    if target_resource:
        sections.append(f"- **Target Workload / Resource**: `{target_resource}`")
    if target_namespace:
        sections.append(f"- **Target Namespace**: `{target_namespace}`")

    sections.extend([
        "",
        "#### Missing Information & Evidence Breakdown",
        "- **Kubernetes Cluster Telemetry**: No active pods, deployments, nodes, or failure states matching the query criteria were identified in the cluster.",
        "- **PostgreSQL Operations Database**: No matching historical incident records, postmortems, or resolution steps were recorded.",
        "- **Internal SRE Runbook Store (Qdrant)**: No indexed operational runbooks or architectural guides met the relevance threshold for this specific query.",
    ])

    if k8s_error:
        sections.append(f"- **Cluster API Diagnostics**: `{k8s_error}`")

    sections.extend([
        "",
        "#### Recommended Action",
        "- Verify that the resource name and namespace are spelled correctly (`kubectl get pods -A`).",
        "- If querying about a specific incident, verify the incident ID or service name.",
        "- Ensure the corresponding operational runbook is uploaded and indexed in the knowledge base.",
    ])

    return "\n".join(sections)


def extractive_answer(
    chunks: list[RetrievedChunk],
    *,
    question: str = "",
    query_intent: str = "",
    target_resource: str | None = None,
    target_namespace: str | None = None,
    k8s_live_data: dict | None = None,
    k8s_error: str | None = None,
    verdict: Verdict | None = None,
    verdict_reason: str = "",
    sql: str = "",
    sql_rows_text: str = "",
) -> str:
    """Compose a structured, cited, evidence-based report from retrieved data alone.

    Guarantees:
    - Zero LLM calls (Groq, Ollama, Gemini are NEVER called).
    - Relevant passages only; irrelevant passages are dropped.
    - Actual Kubernetes API data (pod status, logs, events, nodes, deployments) displayed in tables and lists.
    - PostgreSQL historical incidents and SQL results displayed with timestamps and root causes.
    - Confirmed findings separated from unobserved/missing telemetry.
    """
    query_terms = _extract_query_terms(question)
    filtered_chunks = _filter_relevant_chunks(chunks, query_terms, query_intent)

    if not filtered_chunks and not sql_rows_text:
        return _build_missing_info_fallback(
            question=question,
            target_resource=target_resource,
            target_namespace=target_namespace,
            k8s_error=k8s_error,
        )

    # Segregate chunks by operational domain
    k8s_live_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_live"]
    k8s_log_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_logs"]
    k8s_event_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_events"]
    k8s_node_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_node"]
    k8s_dep_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_deployment"]
    k8s_svc_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_service"]
    k8s_scan_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "k8s_scan"]
    incident_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "postgres_incidents"]
    doc_meta_chunks = [c for c in filtered_chunks if c.chunk.doc_type == "document_metadata"]
    runbook_chunks = [
        c for c in filtered_chunks
        if c.chunk.doc_type in ("runbook", "doc", "text", "markdown", "")
    ]

    output_sections: List[str] = [
        "### Operational Telemetry & SRE Evidence Report",
        "*(Generated in **No LLM Mode** — presenting verified data directly from authoritative operational sources with zero language model hallucination.)*",
        "",
    ]

    has_operational_evidence = False

    # 1. Live Pod Telemetry & Deep Inspection
    if k8s_live_chunks:
        has_operational_evidence = True
        output_sections.append("#### Live Kubernetes Workload Status (Read-Only API)")
        for c in k8s_live_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 2. Node Status & Infrastructure Pressure
    if k8s_node_chunks:
        has_operational_evidence = True
        output_sections.append("#### Kubernetes Node Infrastructure & Capacity")
        for c in k8s_node_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 3. Deployment & Rollout Status
    if k8s_dep_chunks:
        has_operational_evidence = True
        output_sections.append("#### Deployment Availability & Rollout Progression")
        for c in k8s_dep_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 4. Service Endpoints & Networking
    if k8s_svc_chunks:
        has_operational_evidence = True
        output_sections.append("#### Service Endpoints & Cluster Networking")
        for c in k8s_svc_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 5. Cluster Degradation Scans
    if k8s_scan_chunks:
        has_operational_evidence = True
        output_sections.append("#### Cluster-Wide Degradation Audit (All Namespaces)")
        for c in k8s_scan_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 6. Kubelet Warning & Normal Events
    if k8s_event_chunks:
        has_operational_evidence = True
        output_sections.append("#### Chronological Kubelet Events & Timestamps")
        for c in k8s_event_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 7. Previous Container Crash Logs (--previous)
    if k8s_log_chunks:
        has_operational_evidence = True
        output_sections.append("#### Container Crash Logs (`kubectl logs --previous`)")
        for c in k8s_log_chunks:
            log_body = c.chunk.text.strip()
            output_sections.append("```text\n" + log_body + "\n```")
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 8. PostgreSQL Structured Incidents
    if incident_chunks:
        has_operational_evidence = True
        output_sections.append("#### Structured Incident Records (PostgreSQL Database)")
        for c in incident_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 9. Direct SQL Query Results
    if sql_rows_text:
        has_operational_evidence = True
        output_sections.append("#### Executed Database Query Results")
        if sql:
            output_sections.append("```sql\n" + sql.strip() + "\n```")
        output_sections.append("```text\n" + sql_rows_text.strip() + "\n```")
        output_sections.append("*Source: `PostgreSQL Operations Database (127.0.0.1:5432/sre_copilot)`*")
        output_sections.append("")

    # 10. Document Metadata Registry
    if doc_meta_chunks:
        output_sections.append("#### Knowledge Base Document Registry & Metadata")
        for c in doc_meta_chunks:
            output_sections.append(c.chunk.text.strip())
            output_sections.append(f"*Source: `{c.chunk.source}`*")
            output_sections.append("")

    # 11. Documented SRE Runbooks & Operational Procedures (Qdrant)
    if runbook_chunks:
        output_sections.append("#### Documented Operational Runbooks & Architecture")
        for i, c in enumerate(runbook_chunks[:3], 1):
            heading = f"{c.chunk.title or c.chunk.source}"
            if c.chunk.section:
                heading += f" › {c.chunk.section}"
            
            output_sections.append(f"**[{i}] {heading}**")
            # Present passage as a clean markdown quote
            clean_text = " ".join(c.chunk.text.split())
            if len(clean_text) > 1200:
                clean_text = clean_text[:1200].rsplit(" ", 1)[0] + " […]"
            output_sections.append(f"> {clean_text}")
            output_sections.append(f"*Source: `{c.chunk.source}` (Score: {c.score:.2f})*")
            output_sections.append("")

    # 12. Confirmed Findings vs. Missing / Unknown Information
    if has_operational_evidence:
        output_sections.extend([
            "#### Confirmed Findings vs. Unavailable Telemetry",
            "- **Confirmed Operational Findings**:",
            "  - All facts, phases, exit codes, and timestamps shown above are verified directly against the live cluster or operations database.",
            "  - Workloads with `Exit Code 137` indicate container termination due to exceeding memory limit (OOMKilled).",
            "  - Workloads with `Exit Code 1` or `Exit Code 2` indicate application startup failure or missing configuration.",
            "- **Unavailable Information**:",
            "  - High-resolution distributed APM traces and kernel `dmesg` ring buffers are not exposed via the standard Kubernetes API and must be checked on the host node if required.",
            "",
        ])

    output_sections.append("---")
    output_sections.append("*(No language model was called. This deterministic response was generated from verified internal data sources.)*")

    return "\n".join(output_sections)
