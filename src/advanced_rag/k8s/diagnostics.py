"""Live Kubernetes diagnostics, root-cause inspection, and PostgreSQL incident linkage.

Provides deep operational data retrieval for SRE Copilot:
- Live resource identification from user queries (pods, namespaces, deployments, nodes)
- Deep container state inspection (termination reasons, exit codes, restart counts, resource limits)
- Current and previous container logs
- Relevant Kubernetes warning events
- Historical incident records and resolutions from PostgreSQL
- Structured formatting as high-priority RetrievedChunks for LangGraph
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, or_, select

from advanced_rag.db.models import (
    ContainerLogMetadataRecord,
    IncidentRecord,
    UserQueryRecord,
)
from advanced_rag.db.session import get_db_session
from advanced_rag.intent import (
    FAILURE_KEYWORDS,
    KNOWN_NAMESPACES,
    KNOWN_WORKLOADS,
    QueryCategory,
    QueryClassification,
    classify_query,
)
from advanced_rag.k8s import client as k8s
from advanced_rag.models import Chunk, RetrievedChunk

logger = logging.getLogger(__name__)


@dataclass
class OperationalQueryInfo:
    """Extracted operational intent and target resource pointers."""

    is_operational: bool = False
    category: str = "general"
    resource_type: Optional[str] = None  # pod, deployment, node, service, namespace, cluster
    resource_name: Optional[str] = None
    namespace: Optional[str] = None
    cluster: Optional[str] = None
    symptoms: List[str] = field(default_factory=list)
    scan_all_degraded: bool = False


@dataclass
class LiveResourceDetail:
    """Live details extracted from Kubernetes API for a specific resource."""

    resource_type: str
    name: str
    namespace: str
    phase: str
    ready: bool = False
    node_name: Optional[str] = None
    pod_ip: Optional[str] = None
    host_ip: Optional[str] = None
    restart_count: int = 0
    start_time: Optional[str] = None
    container_states: List[Dict[str, Any]] = field(default_factory=list)
    termination_reasons: List[str] = field(default_factory=list)
    exit_codes: List[int] = field(default_factory=list)
    resource_limits: Dict[str, Any] = field(default_factory=dict)
    resource_requests: Dict[str, Any] = field(default_factory=dict)
    images: List[str] = field(default_factory=list)
    current_logs: str = ""
    previous_logs: str = ""
    events: List[Dict[str, Any]] = field(default_factory=list)
    raw_status: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LiveDiagnosticsResult:
    """Full operational diagnostic result across K8s API and PostgreSQL."""

    query_info: OperationalQueryInfo
    cluster_version: str = ""
    cluster_name: str = "kind-rag-advanced"
    target_resources: List[LiveResourceDetail] = field(default_factory=list)
    target_nodes: List[Dict[str, Any]] = field(default_factory=list)
    target_deployments: List[Dict[str, Any]] = field(default_factory=list)
    target_services: List[Dict[str, Any]] = field(default_factory=list)
    degraded_workloads: List[Dict[str, Any]] = field(default_factory=list)
    failed_container_logs: Dict[str, str] = field(default_factory=dict)
    incidents: List[Dict[str, Any]] = field(default_factory=list)
    historical_logs: List[Dict[str, Any]] = field(default_factory=list)
    k8s_available: bool = True
    error_message: Optional[str] = None


def identify_operational_intent(question: str) -> OperationalQueryInfo:
    """Parse question to identify if it targets live cluster state or troubleshooting."""
    cls = classify_query(question)
    return OperationalQueryInfo(
        is_operational=cls.is_operational,
        category=cls.category.value,
        resource_type=cls.resource_type,
        resource_name=cls.resource_name,
        namespace=cls.namespace,
        cluster=cls.cluster,
        symptoms=cls.symptoms,
        scan_all_degraded=cls.scan_all_degraded,
    )


def inspect_pod_deep(pod_dict: Dict[str, Any], namespace: str) -> LiveResourceDetail:
    """Extract in-depth status, exit codes, container states, logs, and events for a pod."""
    meta = pod_dict.get("metadata", {})
    spec = pod_dict.get("spec", {})
    st = pod_dict.get("status", {})
    pod_name = meta.get("name", "unknown")
    ns = meta.get("namespace", namespace)

    phase = st.get("phase", "Unknown")
    node_name = spec.get("nodeName")
    pod_ip = st.get("podIP")
    host_ip = st.get("hostIP")
    start_time = st.get("startTime")

    # Inspect conditions
    conditions = st.get("conditions", [])
    ready = any(c.get("type") == "Ready" and c.get("status") == "True" for c in conditions)

    container_states = []
    termination_reasons = []
    exit_codes = []
    restart_count = 0
    images = []

    # Spec containers for limits/requests and images
    spec_containers = {c.get("name"): c for c in spec.get("containers", [])}
    resource_limits = {}
    resource_requests = {}
    for c_name, c_spec in spec_containers.items():
        res = c_spec.get("resources", {})
        if res.get("limits"):
            resource_limits[c_name] = res["limits"]
        if res.get("requests"):
            resource_requests[c_name] = res["requests"]
        if c_spec.get("image"):
            images.append(c_spec.get("image"))

    # Container statuses (actual runtime state)
    statuses = st.get("containerStatuses", [])
    for cs in statuses:
        c_name = cs.get("name", "main")
        restarts = cs.get("restartCount", 0)
        restart_count += restarts
        c_state = cs.get("state", {})
        last_state = cs.get("lastState", {})

        state_summary = {"name": c_name, "restarts": restarts}

        # Current state
        if "waiting" in c_state:
            w = c_state["waiting"]
            reason = w.get("reason", "Waiting")
            msg = w.get("message", "")
            state_summary["current"] = f"Waiting ({reason}): {msg}".strip()
            termination_reasons.append(reason)
        elif "terminated" in c_state:
            t = c_state["terminated"]
            reason = t.get("reason", "Terminated")
            code = t.get("exitCode", -1)
            msg = t.get("message", "")
            state_summary["current"] = f"Terminated ({reason}, exit code {code}): {msg}".strip()
            termination_reasons.append(reason)
            exit_codes.append(code)
        elif "running" in c_state:
            state_summary["current"] = "Running"
        else:
            state_summary["current"] = "Unknown"

        # Last termination state (critical for CrashLoopBackOff)
        if "terminated" in last_state:
            lt = last_state["terminated"]
            l_reason = lt.get("reason", "Terminated")
            l_code = lt.get("exitCode", -1)
            l_msg = lt.get("message", "")
            state_summary["last_termination"] = (
                f"Previous container terminated with reason={l_reason}, exit_code={l_code}"
                + (f" ({l_msg})" if l_msg else "")
            )
            termination_reasons.append(l_reason)
            exit_codes.append(l_code)

        container_states.append(state_summary)

    # Fetch logs (current and previous)
    current_logs = ""
    previous_logs = ""
    try:
        current_logs = k8s.get_pod_logs(pod_name, ns, tail_lines=35)
    except Exception as exc:
        current_logs = f"[Logs unavailable: {exc}]"

    # If restarts occurred, fetch previous logs
    if restart_count > 0 or any("terminated" in cs for cs in [cs.get("lastState", {}) for cs in statuses]):
        try:
            prev = k8s.get_pod_logs(pod_name, ns, tail_lines=35, previous=True)
            if prev and prev.strip():
                previous_logs = prev
        except Exception:
            previous_logs = ""

    # Fetch events for this pod
    pod_events = []
    try:
        all_events = k8s.list_events(ns)
        for ev in all_events:
            obj = ev.get("involvedObject", {})
            if obj.get("name") == pod_name or obj.get("uid") == meta.get("uid"):
                pod_events.append({
                    "type": ev.get("type", "Normal"),
                    "reason": ev.get("reason", ""),
                    "message": ev.get("message", ""),
                    "count": ev.get("count", 1),
                    "last_timestamp": ev.get("lastTimestamp"),
                })
    except Exception as exc:
        logger.warning("Could not fetch events for pod %s/%s: %s", ns, pod_name, exc)

    return LiveResourceDetail(
        resource_type="pod",
        name=pod_name,
        namespace=ns,
        phase=phase,
        ready=ready,
        node_name=node_name,
        pod_ip=pod_ip,
        host_ip=host_ip,
        restart_count=restart_count,
        start_time=start_time,
        container_states=container_states,
        termination_reasons=sorted(set(termination_reasons)),
        exit_codes=sorted(set(exit_codes)),
        resource_limits=resource_limits,
        resource_requests=resource_requests,
        images=images,
        current_logs=current_logs,
        previous_logs=previous_logs,
        events=pod_events,
        raw_status=st,
    )


def _extract_node_detail(n: Dict[str, Any]) -> Dict[str, Any]:
    """Extract readiness, capacity, and pressure conditions from a Node object."""
    meta = n.get("metadata", {})
    st = n.get("status", {})
    conditions = {c.get("type"): c.get("status") for c in st.get("conditions", [])}
    return {
        "name": meta.get("name", "unknown"),
        "ready": conditions.get("Ready") == "True",
        "memory_pressure": conditions.get("MemoryPressure") == "True",
        "disk_pressure": conditions.get("DiskPressure") == "True",
        "pid_pressure": conditions.get("PIDPressure") == "True",
        "capacity": st.get("capacity", {}),
        "allocatable": st.get("allocatable", {}),
        "kubelet_version": st.get("nodeInfo", {}).get("kubeletVersion", "unknown"),
        "os_image": st.get("nodeInfo", {}).get("osImage", "unknown"),
    }


def _extract_deployment_detail(d: Dict[str, Any]) -> Dict[str, Any]:
    """Extract replica count and rollout conditions from a Deployment object."""
    meta = d.get("metadata", {})
    spec = d.get("spec", {})
    st = d.get("status", {})
    conditions = {c.get("type"): c.get("status") for c in st.get("conditions", [])}
    return {
        "name": meta.get("name", "unknown"),
        "namespace": meta.get("namespace", "default"),
        "replicas": spec.get("replicas", 0),
        "available_replicas": st.get("availableReplicas", 0),
        "ready_replicas": st.get("readyReplicas", 0),
        "updated_replicas": st.get("updatedReplicas", 0),
        "conditions": conditions,
    }


def _extract_service_detail(s: Dict[str, Any]) -> Dict[str, Any]:
    """Extract network specifications, cluster IP, and ports from a Service object."""
    meta = s.get("metadata", {})
    spec = s.get("spec", {})
    return {
        "name": meta.get("name", "unknown"),
        "namespace": meta.get("namespace", "default"),
        "type": spec.get("type", "ClusterIP"),
        "cluster_ip": spec.get("clusterIP", "None"),
        "ports": spec.get("ports", []),
        "selector": spec.get("selector", {}),
    }


def retrieve_live_diagnostics(query_info: OperationalQueryInfo) -> LiveDiagnosticsResult:
    """Retrieve live cluster information from Kubernetes API and structured incidents from PostgreSQL."""
    result = LiveDiagnosticsResult(query_info=query_info)

    # 1. Live Kubernetes API queries
    try:
        result.cluster_version = k8s.get_cluster_version()
    except Exception as exc:
        result.k8s_available = False
        result.error_message = f"Kubernetes API unreachable: {exc}"
        logger.warning("Live Kubernetes API unavailable: %s", exc)

    if result.k8s_available:
        try:
            # Case 1: Node Query
            if query_info.resource_type == "node":
                if query_info.resource_name and query_info.resource_name not in ("node", "nodes", "worker", "worker-nodes"):
                    n = k8s.get_node(query_info.resource_name)
                    if n:
                        result.target_nodes.append(_extract_node_detail(n))
                    else:
                        result.error_message = f"Node '{query_info.resource_name}' was not found in cluster."
                else:
                    nodes_list = k8s.list_nodes()
                    for n in nodes_list:
                        result.target_nodes.append(_extract_node_detail(n))

            # Case 2: Deployment Query
            elif query_info.resource_type == "deployment":
                ns = query_info.namespace or "default"
                if query_info.resource_name and query_info.resource_name not in ("deployment", "deployments", "deploy"):
                    d = k8s.get_deployment(query_info.resource_name, ns)
                    if d:
                        result.target_deployments.append(_extract_deployment_detail(d))
                    else:
                        result.error_message = f"Deployment '{query_info.resource_name}' not found in namespace '{ns}'."
                else:
                    deps = k8s.list_deployments(query_info.namespace)
                    for d in deps:
                        result.target_deployments.append(_extract_deployment_detail(d))

            # Case 3: Service Query
            elif query_info.resource_type == "service":
                ns = query_info.namespace or "default"
                if query_info.resource_name and query_info.resource_name not in ("service", "services", "svc"):
                    s = k8s.get_service(query_info.resource_name, ns)
                    if s:
                        result.target_services.append(_extract_service_detail(s))
                    else:
                        result.error_message = f"Service '{query_info.resource_name}' not found in namespace '{ns}'."
                else:
                    svcs = k8s.list_services(query_info.namespace)
                    for s in svcs:
                        result.target_services.append(_extract_service_detail(s))

            # Case 4: Specific Pod Query (Strict matching - never substitute)
            elif (
                query_info.resource_name
                and query_info.resource_name not in ("pod", "pods", "container", "containers")
                and query_info.resource_type not in ("incident", "document")
                and query_info.category not in ("historical_incidents", "document_metadata")
            ):
                ns = query_info.namespace or "default"
                if not query_info.namespace:
                    all_pods = k8s.list_pods()
                    matching = [p for p in all_pods if p.get("metadata", {}).get("name") == query_info.resource_name]
                    if not matching and len(query_info.resource_name) >= 3 and not query_info.resource_name.isdigit():
                        matching = [
                            p for p in all_pods
                            if query_info.resource_name in p.get("metadata", {}).get("name", "")
                        ]
                    if matching:
                        target_pod = matching[0]
                        ns = target_pod.get("metadata", {}).get("namespace", "default")
                        detail = inspect_pod_deep(target_pod, ns)
                        result.target_resources.append(detail)
                    else:
                        result.error_message = f"Pod '{query_info.resource_name}' was not found in the cluster."
                else:
                    pod_raw = k8s.get_pod(query_info.resource_name, ns)
                    if pod_raw:
                        detail = inspect_pod_deep(pod_raw, ns)
                        result.target_resources.append(detail)
                    else:
                        pods_in_ns = k8s.list_pods(ns)
                        matches = [
                            p for p in pods_in_ns
                            if query_info.resource_name in p.get("metadata", {}).get("name", "")
                        ]
                        if matches:
                            detail = inspect_pod_deep(matches[0], ns)
                            result.target_resources.append(detail)
                        else:
                            result.error_message = f"Pod '{query_info.resource_name}' was not found in namespace '{ns}'."

            # Case 5: Cluster-Wide Scan across all namespaces
            if query_info.scan_all_degraded or (not query_info.resource_name and query_info.resource_type not in ("node", "deployment", "service")):
                raw_pods = k8s.list_pods(query_info.namespace)
                degraded = []
                for p in raw_pods:
                    m = p.get("metadata", {})
                    st = p.get("status", {})
                    p_name = m.get("name")
                    p_ns = m.get("namespace", "default")
                    phase = st.get("phase", "Unknown")

                    c_statuses = st.get("containerStatuses", [])
                    total_restarts = sum(cs.get("restartCount", 0) for cs in c_statuses)
                    abnormal_reasons = []
                    last_exit_codes = []

                    for cs in c_statuses:
                        w = cs.get("state", {}).get("waiting", {})
                        if w.get("reason") in ("CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull", "ContainerCannotRun", "Error", "CreateContainerConfigError"):
                            abnormal_reasons.append(w.get("reason"))
                        t = cs.get("state", {}).get("terminated", {})
                        if t.get("reason") in ("OOMKilled", "Error", "ContainerCannotRun"):
                            abnormal_reasons.append(t.get("reason"))
                            if "exitCode" in t:
                                last_exit_codes.append(t["exitCode"])
                        lt = cs.get("lastState", {}).get("terminated", {})
                        if lt.get("reason"):
                            abnormal_reasons.append(lt.get("reason"))
                            if "exitCode" in lt:
                                last_exit_codes.append(lt["exitCode"])

                    is_degraded = (
                        phase not in ("Running", "Succeeded")
                        or total_restarts > 0
                        or bool(abnormal_reasons)
                    )

                    if is_degraded:
                        degraded.append({
                            "name": p_name,
                            "namespace": p_ns,
                            "phase": phase,
                            "restarts": total_restarts,
                            "reasons": list(set(abnormal_reasons)),
                            "exit_codes": list(set(last_exit_codes)),
                        })

                result.degraded_workloads = degraded

                # Multi-pod failed container log capture
                if any(w in query_info.symptoms for w in ("logs", "failed", "crash")) or "log" in query_info.symptoms:
                    for deg in degraded[:3]:
                        key = f"{deg['namespace']}/{deg['name']}"
                        p_logs = ""
                        try:
                            p_logs = k8s.get_pod_logs(deg["name"], deg["namespace"], tail_lines=15, previous=True)
                        except Exception:
                            pass
                        if not p_logs or not p_logs.strip():
                            try:
                                p_logs = k8s.get_pod_logs(deg["name"], deg["namespace"], tail_lines=15)
                            except Exception:
                                pass
                        if p_logs and p_logs.strip():
                            result.failed_container_logs[key] = p_logs.strip()

        except Exception as exc:
            logger.error("Error inspecting Kubernetes resources: %s", exc)
            result.error_message = f"Kubernetes inspection error: {exc}"

    # 2. Query PostgreSQL for structured incident records & historical resolutions
    try:
        with get_db_session() as session:
            inc_query = select(IncidentRecord)

            # Check for specific incident ID query
            id_match = None
            if query_info.resource_name and query_info.resource_name.isdigit():
                id_match = int(query_info.resource_name)

            if id_match is not None:
                inc_query = inc_query.where(IncidentRecord.id == id_match)
            else:
                inc_query = inc_query.order_by(desc(IncidentRecord.created_at)).limit(10)

            all_incidents = session.scalars(inc_query).all()

            matched_incidents = []
            for inc in all_incidents:
                text_to_match = f"{inc.title} {inc.description} {inc.affected_resources or ''} {inc.service} {inc.severity}".lower()
                is_match = False
                if query_info.resource_name and query_info.resource_name.lower() in text_to_match:
                    is_match = True
                elif query_info.namespace and query_info.namespace.lower() in text_to_match:
                    is_match = True
                elif any(sym.lower() in text_to_match for sym in query_info.symptoms):
                    is_match = True

                if is_match or not query_info.resource_name or id_match is not None:
                    matched_incidents.append(inc.to_dict())

            result.incidents = matched_incidents[:5]

    except Exception as exc:
        logger.warning("Could not query PostgreSQL incidents: %s", exc)

    return result


def build_diagnostic_chunks(diag: LiveDiagnosticsResult) -> List[RetrievedChunk]:
    """Convert live Kubernetes data and PostgreSQL incidents into prioritized RetrievedChunk blocks.

    These blocks are prepended into the retrieval context so they receive top citations [1], [2], etc.
    """
    chunks: List[RetrievedChunk] = []
    chunk_index = 1

    # Chunk 1: Live Pod Detailed Diagnostics
    for res in diag.target_resources:
        is_healthy = res.phase == "Running" and res.ready and res.restart_count == 0 and not res.termination_reasons
        status_header = (
            "LIVE KUBERNETES RESOURCE STATUS: HEALTHY & OPERATIONAL (Confirmed from Cluster API)"
            if is_healthy
            else "LIVE KUBERNETES RESOURCE STATUS (Confirmed from Cluster API):"
        )
        text_lines = [
            status_header,
            f"Resource: {res.resource_type.upper()} {res.namespace}/{res.name}",
            f"Phase: {res.phase} | Ready: {res.ready} | Restarts: {res.restart_count}",
            f"Node: {res.node_name or 'unassigned'} | Pod IP: {res.pod_ip or 'none'} | Host IP: {res.host_ip or 'none'}",
            f"Started At: {res.start_time or 'unknown'}",
            f"Images: {', '.join(res.images) if res.images else 'unknown'}",
        ]

        if is_healthy:
            text_lines.append("\nOperational Assessment: All containers are Ready, no restart loops or terminations observed.")
        else:
            if res.container_states:
                text_lines.append("\nContainer States & Termination Details:")
                for cs in res.container_states:
                    text_lines.append(f"  - Container '{cs.get('name')}': Current={cs.get('current')}")
                    if cs.get("last_termination"):
                        text_lines.append(f"    Last Termination: {cs.get('last_termination')}")

            if res.termination_reasons:
                text_lines.append(f"Termination Reasons Observed: {', '.join(res.termination_reasons)}")
            if res.exit_codes:
                text_lines.append(f"Observed Exit Codes: {res.exit_codes}")

        if res.resource_limits or res.resource_requests:
            text_lines.append("\nResource Configuration:")
            if res.resource_limits:
                text_lines.append(f"  Limits: {res.resource_limits}")
            if res.resource_requests:
                text_lines.append(f"  Requests: {res.resource_requests}")

        chunk_text = "\n".join(text_lines)
        c = Chunk(
            id=f"k8s-live-{res.namespace}-{res.name}",
            text=chunk_text,
            source=f"k8s://cluster/{res.namespace}/pods/{res.name}",
            title="Live Kubernetes Pod Inspection",
            section=f"{res.namespace}/{res.name}",
            doc_type="k8s_live",
            metadata={"cluster": diag.cluster_name, "version": diag.cluster_version},
        )
        chunks.append(
            RetrievedChunk(
                chunk=c,
                retrieval_score=1.0,
                rerank_score=1.0,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

        # Chunk 2: Live Container Logs (tail-bounded)
        log_parts = []
        if res.current_logs and res.current_logs.strip():
            curr = res.current_logs.strip()
            if len(curr) > 1500:
                curr = "...[earlier log lines truncated]...\n" + curr[-1500:]
            log_parts.append(f"--- CURRENT CONTAINER LOGS (tail) ---\n{curr}")
        if res.previous_logs and res.previous_logs.strip():
            prev = res.previous_logs.strip()
            if len(prev) > 2000:
                prev = "...[earlier log lines truncated]...\n" + prev[-2000:]
            log_parts.append(f"--- PREVIOUS CRASHED CONTAINER LOGS (--previous) ---\n{prev}")

        if log_parts:
            c_log = Chunk(
                id=f"k8s-logs-{res.namespace}-{res.name}",
                text="\n\n".join(log_parts),
                source=f"k8s://logs/{res.namespace}/{res.name}",
                title="Live Container Logs",
                section=f"{res.namespace}/{res.name} logs",
                doc_type="k8s_logs",
            )
            chunks.append(
                RetrievedChunk(
                    chunk=c_log,
                    retrieval_score=0.99,
                    rerank_score=0.99,
                    rerank_is_authoritative=True,
                    dense_rank=chunk_index,
                )
            )
            chunk_index += 1

        # Chunk 3: Live Kubernetes Events
        if res.events:
            ev_lines = ["LIVE KUBERNETES EVENTS (Cluster Event Stream):"]
            for ev in res.events[:6]:
                ev_lines.append(
                    f"  [{ev.get('type')}] Reason: {ev.get('reason')} (Count: {ev.get('count', 1)}) - {ev.get('message')}"
                )
            c_ev = Chunk(
                id=f"k8s-events-{res.namespace}-{res.name}",
                text="\n".join(ev_lines),
                source=f"k8s://events/{res.namespace}/{res.name}",
                title="Live Kubernetes Events",
                section=f"{res.namespace}/{res.name} events",
                doc_type="k8s_events",
            )
            chunks.append(
                RetrievedChunk(
                    chunk=c_ev,
                    retrieval_score=0.98,
                    rerank_score=0.98,
                    rerank_is_authoritative=True,
                    dense_rank=chunk_index,
                )
            )
            chunk_index += 1

    # Chunk: Live Node Inspection
    if diag.target_nodes:
        node_lines = [f"LIVE KUBERNETES NODE STATUS ({len(diag.target_nodes)} nodes inspected):"]
        for n in diag.target_nodes:
            ready_str = "READY" if n.get("ready") else "NOT READY"
            pressures = []
            if n.get("memory_pressure"):
                pressures.append("MemoryPressure")
            if n.get("disk_pressure"):
                pressures.append("DiskPressure")
            if n.get("pid_pressure"):
                pressures.append("PIDPressure")
            pressure_str = f"| Pressures: {', '.join(pressures)}" if pressures else "| Pressures: None"
            node_lines.append(
                f"- Node '{n.get('name')}': Status={ready_str} {pressure_str} | Kubelet={n.get('kubelet_version')}"
            )
            if n.get("allocatable"):
                alloc = n.get("allocatable", {})
                node_lines.append(f"  Allocatable: CPU={alloc.get('cpu', 'N/A')}, Memory={alloc.get('memory', 'N/A')}, Pods={alloc.get('pods', 'N/A')}")

        c_node = Chunk(
            id="k8s-live-nodes",
            text="\n".join(node_lines),
            source="k8s://cluster/nodes/status",
            title="Live Kubernetes Node Status",
            section="Node Readiness & Pressure",
            doc_type="k8s_node",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_node,
                retrieval_score=1.0,
                rerank_score=1.0,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: Live Deployment Inspection
    if diag.target_deployments:
        dep_lines = [f"LIVE KUBERNETES DEPLOYMENT STATUS ({len(diag.target_deployments)} deployments):"]
        for d in diag.target_deployments:
            dep_lines.append(
                f"- Deployment {d.get('namespace')}/{d.get('name')}: "
                f"Desired={d.get('replicas')}, Available={d.get('available_replicas')}, Ready={d.get('ready_replicas')}, Updated={d.get('updated_replicas')}"
            )
            conds = d.get("conditions", {})
            if conds:
                dep_lines.append(f"  Conditions: Available={conds.get('Available', 'Unknown')}, Progressing={conds.get('Progressing', 'Unknown')}")

        c_dep = Chunk(
            id="k8s-live-deployments",
            text="\n".join(dep_lines),
            source="k8s://cluster/deployments/status",
            title="Live Kubernetes Deployment Status",
            section="Deployment Availability",
            doc_type="k8s_deployment",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_dep,
                retrieval_score=1.0,
                rerank_score=1.0,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: Live Service Inspection
    if diag.target_services:
        svc_lines = [f"LIVE KUBERNETES SERVICE STATUS ({len(diag.target_services)} services):"]
        for s in diag.target_services:
            svc_lines.append(
                f"- Service {s.get('namespace')}/{s.get('name')}: Type={s.get('type')}, ClusterIP={s.get('cluster_ip')}, Selector={s.get('selector')}"
            )
            if s.get("ports"):
                svc_lines.append(f"  Ports: {s.get('ports')}")

        c_svc = Chunk(
            id="k8s-live-services",
            text="\n".join(svc_lines),
            source="k8s://cluster/services/status",
            title="Live Kubernetes Service Status",
            section="Service Endpoints",
            doc_type="k8s_service",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_svc,
                retrieval_score=1.0,
                rerank_score=1.0,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: Multi-Pod Failed Container Logs
    if diag.failed_container_logs:
        failed_log_lines = ["LIVE CONTAINER PREVIOUS LOGS FOR FAILED WORKLOADS (--previous):"]
        for pod_key, log_text in diag.failed_container_logs.items():
            failed_log_lines.append(f"\n--- Logs for {pod_key} ---")
            lines = log_text.splitlines()[-12:]
            failed_log_lines.append("\n".join(lines))

        c_flog = Chunk(
            id="k8s-failed-container-logs",
            text="\n".join(failed_log_lines),
            source="k8s://cluster/logs/failed-containers",
            title="Live Logs of Failed Containers",
            section="Failed Workload Logs",
            doc_type="k8s_logs",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_flog,
                retrieval_score=0.99,
                rerank_score=0.99,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: Degraded Workloads Summary
    if diag.degraded_workloads and (diag.query_info.scan_all_degraded or not diag.target_resources):
        deg_lines = [
            f"LIVE CLUSTER SCAN: DEGRADED WORKLOADS ({len(diag.degraded_workloads)} pods degraded):",
        ]
        for d in diag.degraded_workloads:
            reasons_str = f"Reasons: {', '.join(d['reasons'])}" if d['reasons'] else ""
            exit_str = f"ExitCodes: {d['exit_codes']}" if d['exit_codes'] else ""
            deg_lines.append(
                f"- {d['namespace']}/{d['name']}: Phase={d['phase']}, Restarts={d['restarts']} {reasons_str} {exit_str}".strip()
            )
        c_deg = Chunk(
            id="k8s-cluster-degraded-scan",
            text="\n".join(deg_lines),
            source="k8s://cluster/workloads/degraded",
            title="Live Cluster Degraded Workloads Scan",
            section="Cluster Workload Health",
            doc_type="k8s_scan",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_deg,
                retrieval_score=0.97,
                rerank_score=0.97,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: PostgreSQL Structured Incident Records
    if diag.incidents:
        inc_lines = ["POSTGRESQL STRUCTURED SRE INCIDENT RECORDS (Historical & Active):"]
        for inc in diag.incidents[:3]:
            inc_lines.append(
                f"Incident #{inc.get('id')}: [{inc.get('severity', 'sev2').upper()}] {inc.get('title')}\n"
                f"  Status: {inc.get('resolution_status')} | Category: {inc.get('root_cause_category')}\n"
                f"  Description: {inc.get('description')}\n"
                f"  Affected Resources: {inc.get('affected_resources')}\n"
                f"  Recommended Troubleshooting: {inc.get('troubleshooting_actions')}"
            )
        c_inc = Chunk(
            id=f"pg-incidents-{len(diag.incidents)}",
            text="\n\n".join(inc_lines),
            source="postgresql://sre_copilot/incidents",
            title="PostgreSQL SRE Incident Database",
            section="Historical & Open Incidents",
            doc_type="postgres_incidents",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_inc,
                retrieval_score=0.96,
                rerank_score=0.96,
                rerank_is_authoritative=True,
                dense_rank=chunk_index,
            )
        )
        chunk_index += 1

    # Chunk: If Kubernetes API error occurred or resource not found
    if not diag.k8s_available or (diag.query_info.is_operational and diag.error_message and not chunks):
        c_err = Chunk(
            id="k8s-api-unavailable",
            text=(
                f"LIVE KUBERNETES API ERROR: Could not connect to cluster API.\n"
                f"Error detail: {diag.error_message}\n"
                f"STATUS: Live cluster telemetry is currently unavailable. "
                f"Answers must be based on internal runbooks and historical incident database records only."
            ),
            source="k8s://cluster/status/unavailable",
            title="Kubernetes API Telemetry Status",
            section="API Connection Error",
            doc_type="k8s_error",
        )
        chunks.append(
            RetrievedChunk(
                chunk=c_err,
                retrieval_score=1.0,
                rerank_score=1.0,
                rerank_is_authoritative=True,
                dense_rank=1,
            )
        )

    return chunks
