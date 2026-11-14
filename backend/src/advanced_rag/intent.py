"""Intelligent Query Classification and Resource Identification for SRE Copilot.

Classifies user questions into distinct operational and architectural intents:
- LIVE_K8S_TROUBLESHOOT: Targeted live triage of a specific pod, node, deployment, service.
- CLUSTER_SCAN: Cluster-wide scans for degraded workloads, high restarts, OOMKilled pods across namespaces.
- HISTORICAL_INCIDENTS: Structured incident records, resolutions, postmortems in PostgreSQL.
- POSTGRES_SQL: Analytical aggregation and tabular queries against the ops database (Text2SQL).
- QDRANT_RUNBOOK: Architectural guides, operational runbooks, and indexed documentation in Qdrant.
- CACHE_STATUS: Cache performance, hit rate, entries, and memory tier statistics.
- GENERAL_KNOWLEDGE: Conceptual Kubernetes explanations not requiring live cluster or DB access.
- EXTERNAL_DOCS: External vendor updates, release notes, or CVEs requiring Tavily search.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, List, Optional, Set


class QueryCategory(StrEnum):
    LIVE_K8S_TROUBLESHOOT = "live_k8s_troubleshoot"
    CLUSTER_SCAN = "cluster_scan"
    HISTORICAL_INCIDENTS = "historical_incidents"
    POSTGRES_SQL = "postgres_sql"
    QDRANT_RUNBOOK = "qdrant_runbook"
    DOCUMENT_METADATA = "document_metadata"
    CACHE_STATUS = "cache_status"
    GENERAL_KNOWLEDGE = "general_knowledge"
    EXTERNAL_DOCS = "external_docs"


# Common failure indicators in Kubernetes environments
FAILURE_KEYWORDS: Set[str] = {
    "crash",
    "crashloop",
    "crashloopbackoff",
    "imagepull",
    "imagepullbackoff",
    "errimagepull",
    "oom",
    "oomkilled",
    "oomkill",
    "error",
    "exit code",
    "failed",
    "failing",
    "restart",
    "restarting",
    "restarts",
    "down",
    "unhealthy",
    "pending",
    "notready",
    "not ready",
    "evicted",
    "terminated",
    "killing",
    "backoff",
    "incident",
    "outage",
    "issue",
    "troubleshoot",
    "investigate",
    "why is",
    "what happened",
    "logs",
    "events",
    "pressure",
    "memorypressure",
    "diskpressure",
    "createcontainerconfigerror",
    "cannotrun",
}

# Known cluster namespaces
KNOWN_NAMESPACES: Set[str] = {
    "default",
    "kube-system",
    "kube-public",
    "kube-node-lease",
    "fault-lab",
    "database",
    "backend",
    "frontend",
    "monitoring",
    "ingress",
}

# Known workloads in demo/standard environments
KNOWN_WORKLOADS: List[str] = [
    "crashloop-demo",
    "imagepull-demo",
    "oomkill-demo",
    "postgres",
    "postgres-0",
    "backend-service",
    "backend",
    "frontend",
    "fastapi-backend",
    "coredns",
]


@dataclass
class QueryClassification:
    """Detailed classification of user question and target resources."""

    category: QueryCategory
    is_operational: bool = False
    resource_type: Optional[str] = None  # pod, node, deployment, service, namespace
    resource_name: Optional[str] = None
    namespace: Optional[str] = None
    cluster: Optional[str] = None
    symptoms: List[str] = field(default_factory=list)
    scan_all_degraded: bool = False
    requires_sql: bool = False
    requires_live_k8s: bool = False
    requires_qdrant: bool = False
    requires_cache_stats: bool = False
    requires_external_search: bool = False


def classify_query(question: str) -> QueryClassification:
    """Classify user query into exact category and identify target resources without substitution."""
    q_lower = question.lower().strip()
    words = set(re.findall(r"\b[a-zA-Z0-9_\-\./]+\b", q_lower))

    # 1. Detect Cache Status Queries
    cache_terms = ["cache status", "cache statistics", "cache stats", "cache hit rate", "cache hit ratio", "cache hits", "cache size", "cache entries", "memory cache"]
    if any(term in q_lower for term in cache_terms) or (("cache" in words) and any(w in words for w in ("stats", "status", "statistics", "hit", "hits", "rate", "metrics"))):
        return QueryClassification(
            category=QueryCategory.CACHE_STATUS,
            is_operational=False,
            requires_cache_stats=True,
        )

    # 2. Detect Failure Symptoms
    detected_symptoms = [kw for kw in FAILURE_KEYWORDS if kw in q_lower]

    # 3. Detect Namespace
    detected_ns = None
    stop_ns_words = {
        "and", "or", "the", "a", "an", "is", "of", "to", "in", "for", "with",
        "all", "any", "not", "show", "describe", "get", "across", "status", "health",
    }
    for ns in KNOWN_NAMESPACES:
        if ns in words:
            detected_ns = ns
            break
    if not detected_ns:
        ns_before_match = re.search(r"\b([a-zA-Z0-9\-]+)\s+namespace\b", q_lower)
        if ns_before_match and ns_before_match.group(1) not in stop_ns_words and ns_before_match.group(1) not in FAILURE_KEYWORDS:
            detected_ns = ns_before_match.group(1)
    if not detected_ns:
        ns_after_match = re.search(r"(?:namespace|-n)(?:\s+|:\s*|=)([a-zA-Z0-9\-]+)\b", q_lower)
        if ns_after_match and ns_after_match.group(1) not in stop_ns_words and ns_after_match.group(1) not in FAILURE_KEYWORDS:
            detected_ns = ns_after_match.group(1)

    # 4. Detect Resource Type
    res_type = None
    if any(k in words for k in ("pod", "pods")):
        res_type = "pod"
    elif any(k in words for k in ("deployment", "deployments", "deploy")):
        res_type = "deployment"
    elif any(k in words for k in ("node", "nodes", "worker", "control-plane")):
        res_type = "node"
    elif any(k in words for k in ("service", "services", "svc")):
        res_type = "service"
    elif any(k in words for k in ("event", "events")):
        res_type = "event"
    elif "namespace" in words and not detected_ns:
        res_type = "namespace"

    # 5. Detect Specific Resource Name (Strict matching - never guess or substitute)
    res_name = None
    stop_words = {
        "the", "this", "my", "a", "all", "any", "in", "is", "failing", "crashing",
        "restarting", "status", "logs", "events", "health", "what", "which", "show",
        "list", "get", "describe", "find", "how", "many", "some", "our", "are",
        "failed", "crashed", "containers", "pods", "services", "nodes", "deployments",
        "worker", "worker-nodes", "workload", "workloads", "application", "cluster",
        "lifecycle", "phases", "architecture", "guide", "documentation", "docs",
        "tutorial", "concepts", "overview", "definition", "configuration", "spec",
        "template", "types", "policy", "policies", "best", "practices",
    }

    # Explicit known workload matches
    for candidate in KNOWN_WORKLOADS:
        if candidate in q_lower:
            res_name = candidate
            if not res_type:
                res_type = "pod"
            break

    # Pattern based resource names: "pod <name>", "service <name>", etc.
    if not res_name:
        inc_m = re.search(r"\bincident\s*#?\s*(\d+)\b", q_lower)
        if inc_m:
            res_name = inc_m.group(1)
            res_type = "incident"

    if not res_name:
        doc_m = re.search(r"(?:document\s+metadata|metadata)\s+(?:for|of)\s+([a-zA-Z0-9_\-]+)", q_lower)
        if doc_m and doc_m.group(1) not in stop_words:
            res_name = doc_m.group(1)
            res_type = "document"

    if not res_name:
        name_patterns = [
            r"([a-zA-Z0-9_\-]+)\s+(?:pod|deployment|service|node)",
            r"(?:pod|deployment|service|node)\s+([a-zA-Z0-9_\-]+)",
            r"(?:why is|status of|logs of|inspect)\s+([a-zA-Z0-9_\-]+)",
        ]
        for pat in name_patterns:
            m = re.search(pat, q_lower)
            if m:
                cand = m.group(1)
                if cand not in stop_words and cand not in FAILURE_KEYWORDS and cand not in KNOWN_NAMESPACES:
                    res_name = cand
                    break

    # 6. Detect Cluster-Wide Scan Intent
    scan_phrases = [
        "what pods", "which pods", "failing pods", "crashing pods",
        "pods failing", "pods crashing", "in crashloop", "crashloopbackoff",
        "all pods", "list pods", "any pods", "are any", "are there any",
        "across the cluster", "across any namespace", "across all namespaces",
        "across namespaces", "cluster health", "cluster status", "any issues",
        "recent incidents", "degraded workloads", "high restarts", "restart counts",
        "oomkilled", "oomkill", "all failed containers", "logs of all",
        "check node status", "all worker nodes", "all nodes", "recurring errors",
        "recurring errors across namespaces",
    ]
    scan_all = False
    if any(phrase in q_lower for phrase in scan_phrases) and not res_name:
        scan_all = True
        res_type = res_type or "pod"
    elif bool(detected_symptoms) and any(w in words for w in ("any", "all", "pods", "workloads", "namespaces")) and not res_name:
        scan_all = True
        res_type = res_type or "pod"

    # 7. Detect Analytical / SQL Queries (how many, counts, tables)
    sql_patterns = [
        r"\bhow many\b",
        r"\bcount of\b",
        r"\btotal number of\b",
        r"\bselect\s+.+\s+from\b",
        r"\bincidents by severity\b",
        r"\bhow many failed deployments\b",
        r"\bhow many sev\d\b",
        r"\baverage resolution\b",
    ]
    is_sql_query = any(re.search(pat, q_lower) for pat in sql_patterns)

    # 8. Detect Historical Incident Lookups
    incident_patterns = [
        r"\bincident\s*#?\s*\d+\b",
        r"\bactive\s+sev\d\b",
        r"\bpast incidents\b",
        r"\bhistorical incidents\b",
        r"\bincident history\b",
        r"\bprevious resolution for\b",
        r"\bpostmortem\b",
        r"\broot cause of incident\b",
        r"\bclosed incidents\b",
    ]
    is_historical_incident = any(re.search(pat, q_lower) for pat in incident_patterns)

    # 8b. Detect Document Metadata & Registry Queries
    doc_meta_patterns = [
        r"\bdocument\s+metadata\b",
        r"\bmetadata\s+(?:for|of)\s+document\b",
        r"\bmetadata\s+of\b",
        r"\bindexed\s+documents\b",
        r"\blist\s+documents\b",
        r"\bdocument\s+registry\b",
        r"\bwhat\s+documents\s+are\s+indexed\b",
        r"\bshow\s+documents\b",
        r"\bregistered\s+documents\b",
    ]
    is_doc_metadata = any(re.search(pat, q_lower) for pat in doc_meta_patterns)

    # 9. Detect External Documentation Queries
    external_patterns = [
        r"\blatest kubernetes\b",
        r"\brelease notes\b",
        r"\bcve\b",
        r"\bexternal documentation\b",
        r"\bvendor documentation\b",
        r"\bchangelog\b",
    ]
    is_external_doc = any(re.search(pat, q_lower) for pat in external_patterns)

    # 10. Detect Runbook & Architectural Queries
    runbook_patterns = [
        r"\bhow (?:do|can) (?:i|we)\b",
        r"\bhow to configure\b",
        r"\brunbook for\b",
        r"\btroubleshooting runbook\b",
        r"\bdocumentation for\b",
        r"\barchitecture guide\b",
        r"\bpod lifecycle phases\b",
        r"\breserve compute resources\b",
        r"\bbest practices for\b",
    ]
    is_runbook = any(re.search(pat, q_lower) for pat in runbook_patterns)

    # 11. Resolve Category
    if is_sql_query:
        return QueryClassification(
            category=QueryCategory.POSTGRES_SQL,
            is_operational=False,
            requires_sql=True,
            resource_type=res_type,
            resource_name=res_name,
            namespace=detected_ns,
            symptoms=detected_symptoms,
        )

    if is_doc_metadata:
        return QueryClassification(
            category=QueryCategory.DOCUMENT_METADATA,
            is_operational=False,
            resource_type=res_type or "document",
            resource_name=res_name,
            namespace=detected_ns,
            requires_live_k8s=False,
            requires_qdrant=False,
        )

    if is_historical_incident:
        return QueryClassification(
            category=QueryCategory.HISTORICAL_INCIDENTS,
            is_operational=True,
            resource_type=res_type,
            resource_name=res_name,
            namespace=detected_ns,
            symptoms=detected_symptoms,
            requires_live_k8s=False,
            requires_qdrant=True,
        )

    if scan_all or (res_type == "node" and not res_name) or ("recurring errors" in q_lower):
        return QueryClassification(
            category=QueryCategory.CLUSTER_SCAN,
            is_operational=True,
            resource_type=res_type or "pod",
            resource_name=None,  # Never substitute
            namespace=detected_ns,
            symptoms=detected_symptoms,
            scan_all_degraded=True,
            requires_live_k8s=True,
            requires_qdrant=False,
        )

    if is_runbook or (
        any(w in words for w in ("documentation", "docs", "runbook", "guide", "phases", "lifecycle"))
        and not has_failure_terms
    ):
        return QueryClassification(
            category=QueryCategory.QDRANT_RUNBOOK,
            is_operational=False,
            requires_qdrant=True,
            resource_type=res_type,
            namespace=detected_ns,
        )

    if bool(res_name) or (bool(detected_ns) and bool(detected_symptoms)) or (res_type and bool(detected_symptoms)):
        return QueryClassification(
            category=QueryCategory.LIVE_K8S_TROUBLESHOOT,
            is_operational=True,
            resource_type=res_type or "pod",
            resource_name=res_name,
            namespace=detected_ns,
            symptoms=detected_symptoms,
            scan_all_degraded=False,
            requires_live_k8s=True,
            requires_qdrant=True,
        )

    if is_external_doc:
        return QueryClassification(
            category=QueryCategory.EXTERNAL_DOCS,
            is_operational=False,
            requires_external_search=True,
        )

    if any(k in words for k in ("limits", "requests", "cgroup", "qos", "eviction", "kubelet", "scheduling", "admission")):
        return QueryClassification(
            category=QueryCategory.QDRANT_RUNBOOK,
            is_operational=False,
            requires_qdrant=True,
        )

    # Default to general knowledge / conceptual
    return QueryClassification(
        category=QueryCategory.GENERAL_KNOWLEDGE,
        is_operational=False,
        requires_qdrant=True,
    )
