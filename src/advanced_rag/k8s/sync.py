"""Synchronize live Kubernetes cluster resources into PostgreSQL structured database.

Stores:
- Cluster info and namespaces
- Nodes, pods, deployments, and services
- Events and selected container log snippets
- Structured incident records for failed or degraded workloads
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from advanced_rag.db.models import (
    ClusterRecord,
    ContainerLogMetadataRecord,
    DeploymentRecord,
    IncidentRecord,
    K8sEventRecord,
    K8sServiceRecord,
    NamespaceRecord,
    NodeRecord,
    PodRecord,
)
from advanced_rag.db.session import get_db_session
from advanced_rag.k8s import client as k8s

logger = logging.getLogger(__name__)


def sync_cluster_state(cluster_name: str = "kind-rag-advanced") -> dict[str, int]:
    """Inspect the live cluster and persist structured resources to PostgreSQL.

    Returns:
        dict[str, int]: Counts of synced records per resource type.
    """
    logger.info("Starting cluster synchronization for '%s'", cluster_name)
    counts = {
        "clusters": 0,
        "namespaces": 0,
        "nodes": 0,
        "deployments": 0,
        "pods": 0,
        "services": 0,
        "events": 0,
        "log_snippets": 0,
        "incidents": 0,
    }

    try:
        raw_version = k8s.get_cluster_version()
        raw_nodes = k8s.list_nodes()
        raw_namespaces = k8s.list_namespaces()
        raw_pods = k8s.list_pods()
        raw_deployments = k8s.list_deployments()
        raw_services = k8s.list_services()
        raw_events = k8s.list_events()
    except Exception as exc:
        logger.error("Failed to query live cluster: %s", exc)
        raise RuntimeError(f"Cluster query failed during sync: {exc}") from exc

    with get_db_session() as session:
        # 1. Cluster Record
        cluster = session.scalar(select(ClusterRecord).where(ClusterRecord.name == cluster_name))
        now = datetime.now(timezone.utc)
        if not cluster:
            cluster = ClusterRecord(
                name=cluster_name,
                region="local",
                environment="development",
                k8s_version=raw_version,
                node_count=len(raw_nodes),
                api_endpoint="https://127.0.0.1:6443",
                status="Ready",
                created_at=now,
                updated_at=now,
            )
            session.add(cluster)
            session.flush()
        else:
            cluster.node_count = len(raw_nodes)
            cluster.k8s_version = raw_version
            cluster.status = "Ready"
            cluster.updated_at = now
            session.flush()
        counts["clusters"] = 1
        cluster_id = cluster.id

        # 2. Namespaces
        for ns in raw_namespaces:
            meta = ns.get("metadata", {})
            ns_name = meta.get("name")
            if not ns_name:
                continue
            rec = session.scalar(
                select(NamespaceRecord).where(
                    NamespaceRecord.cluster_id == cluster_id,
                    NamespaceRecord.name == ns_name,
                )
            )
            labels = json.dumps(meta.get("labels", {}))
            status_phase = ns.get("status", {}).get("phase", "Active")
            if not rec:
                session.add(
                    NamespaceRecord(
                        cluster_id=cluster_id,
                        name=ns_name,
                        status=status_phase,
                        labels_json=labels,
                        created_at=now,
                    )
                )
            else:
                rec.status = status_phase
                rec.labels_json = labels
            counts["namespaces"] += 1

        # 3. Nodes
        for node in raw_nodes:
            meta = node.get("metadata", {})
            node_name = meta.get("name")
            if not node_name:
                continue
            rec = session.scalar(
                select(NodeRecord).where(
                    NodeRecord.cluster_id == cluster_id,
                    NodeRecord.name == node_name,
                )
            )
            status_obj = node.get("status", {})
            capacity = status_obj.get("capacity", {})
            cpu_val = int(capacity.get("cpu", "2"))
            mem_raw = capacity.get("memory", "4000000Ki").replace("Ki", "")
            try:
                mem_gb = max(1, int(mem_raw) // (1024 * 1024))
            except Exception:
                mem_gb = 4

            ready = "Ready"
            for cond in status_obj.get("conditions", []):
                if cond.get("type") == "Ready":
                    ready = "Ready" if cond.get("status") == "True" else "NotReady"
                    break

            addresses = status_obj.get("addresses", [])
            internal_ip = next((a["address"] for a in addresses if a.get("type") == "InternalIP"), None)

            if not rec:
                session.add(
                    NodeRecord(
                        cluster_id=cluster_id,
                        name=node_name,
                        instance_type="kind-node",
                        status=ready,
                        cpu_cores=cpu_val,
                        memory_gb=mem_gb,
                        internal_ip=internal_ip,
                        last_ready_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                rec.status = ready
                rec.cpu_cores = cpu_val
                rec.memory_gb = mem_gb
                rec.internal_ip = internal_ip
                rec.last_ready_at = now
                rec.updated_at = now
            counts["nodes"] += 1

        # 4. Deployments
        for d in raw_deployments:
            meta = d.get("metadata", {})
            spec = d.get("spec", {})
            st = d.get("status", {})
            d_name = meta.get("name")
            d_ns = meta.get("namespace", "default")
            if not d_name:
                continue

            replicas = spec.get("replicas", 1)
            ready_rep = st.get("readyReplicas", 0)
            status_str = "succeeded" if ready_rep >= replicas else "degraded"
            
            # Extract image
            template_spec = spec.get("template", {}).get("spec", {})
            containers = template_spec.get("containers", [])
            image = containers[0].get("image") if containers else None

            rec = session.scalar(
                select(DeploymentRecord).where(
                    DeploymentRecord.cluster_id == cluster_id,
                    DeploymentRecord.namespace == d_ns,
                    DeploymentRecord.name == d_name,
                )
            )
            if not rec:
                session.add(
                    DeploymentRecord(
                        cluster_id=cluster_id,
                        namespace=d_ns,
                        name=d_name,
                        service=d_name,
                        version="latest",
                        deployed_at=now,
                        deployed_by="kubectl",
                        status=status_str,
                        duration_seconds=0,
                        rolled_back=0,
                        replicas=replicas,
                        ready_replicas=ready_rep,
                        image=image,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                rec.replicas = replicas
                rec.ready_replicas = ready_rep
                rec.status = status_str
                rec.image = image
                rec.updated_at = now
            counts["deployments"] += 1

        # 5. Pods & Incident Detection
        for pod in raw_pods:
            meta = pod.get("metadata", {})
            spec = pod.get("spec", {})
            st = pod.get("status", {})
            p_name = meta.get("name")
            p_ns = meta.get("namespace", "default")
            if not p_name:
                continue

            node_name = spec.get("nodeName")
            pod_ip = st.get("podIP")
            phase = st.get("phase", "Unknown")

            # Check for container failure state (e.g. CrashLoopBackOff, ImagePullBackOff, OOMKilled)
            restart_count = 0
            container_statuses = st.get("containerStatuses", [])
            incident_type = None
            incident_reason = None
            for cs in container_statuses:
                restart_count += cs.get("restartCount", 0)
                waiting = cs.get("state", {}).get("waiting", {})
                terminated = cs.get("state", {}).get("terminated", {})
                if waiting.get("reason"):
                    phase = waiting.get("reason")
                    incident_type = waiting.get("reason")
                    incident_reason = waiting.get("message") or incident_type
                elif terminated.get("reason"):
                    phase = terminated.get("reason")
                    incident_type = terminated.get("reason")
                    incident_reason = terminated.get("message") or incident_type

            labels = json.dumps(meta.get("labels", {}))

            rec = session.scalar(
                select(PodRecord).where(
                    PodRecord.cluster_id == cluster_id,
                    PodRecord.namespace == p_ns,
                    PodRecord.name == p_name,
                )
            )
            if not rec:
                session.add(
                    PodRecord(
                        cluster_id=cluster_id,
                        namespace=p_ns,
                        name=p_name,
                        node_name=node_name,
                        phase=phase,
                        pod_ip=pod_ip,
                        restart_count=restart_count,
                        labels_json=labels,
                        started_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                rec.phase = phase
                rec.pod_ip = pod_ip
                rec.restart_count = restart_count
                rec.node_name = node_name
                rec.updated_at = now
            counts["pods"] += 1

            # Incident creation for degraded workloads
            if incident_type in ("CrashLoopBackOff", "ImagePullBackOff", "OOMKilled", "Error"):
                root_cause = "bad_deploy"
                if incident_type == "OOMKilled":
                    root_cause = "resource_exhaustion"
                elif incident_type == "ImagePullBackOff":
                    root_cause = "config_error"
                elif incident_type == "CrashLoopBackOff":
                    root_cause = "bad_deploy"

                inc_title = f"{incident_type} in {p_ns}/{p_name}"
                inc_rec = session.scalar(
                    select(IncidentRecord).where(
                        IncidentRecord.cluster_id == cluster_id,
                        IncidentRecord.title == inc_title,
                        IncidentRecord.resolution_status == "open",
                    )
                )
                if not inc_rec:
                    session.add(
                        IncidentRecord(
                            cluster_id=cluster_id,
                            service=p_name.split("-")[0],
                            severity="sev2" if p_ns != "kube-system" else "sev1",
                            title=inc_title,
                            description=f"Pod {p_name} in namespace {p_ns} entered {incident_type}. Detail: {incident_reason}",
                            root_cause_category=root_cause,
                            affected_resources=json.dumps([f"{p_ns}/{p_name}"]),
                            troubleshooting_actions=f"Inspect pod logs: kubectl logs {p_name} -n {p_ns}. Check resource limits and image tag.",
                            resolution_status="open",
                            started_at=now,
                            customer_impacting=1 if p_ns in ("frontend", "backend") else 0,
                            created_at=now,
                            updated_at=now,
                        )
                    )
                    counts["incidents"] += 1

                # Capture structured error log snippet
                try:
                    logs = k8s.get_pod_logs(p_name, p_ns, tail_lines=15)
                    if logs and logs.strip():
                        session.add(
                            ContainerLogMetadataRecord(
                                pod_name=p_name,
                                namespace=p_ns,
                                container_name="main",
                                log_level="ERROR",
                                log_snippet=logs[:2000],
                                log_timestamp=now,
                                log_source="stdout",
                                error_code=incident_type,
                                created_at=now,
                            )
                        )
                        counts["log_snippets"] += 1
                except Exception as log_err:
                    logger.debug("Could not tail logs for %s: %s", p_name, log_err)

        # 6. Services
        for svc in raw_services:
            meta = svc.get("metadata", {})
            spec = svc.get("spec", {})
            s_name = meta.get("name")
            s_ns = meta.get("namespace", "default")
            if not s_name:
                continue

            stype = spec.get("type", "ClusterIP")
            cip = spec.get("clusterIP")
            ports = json.dumps(spec.get("ports", []))
            selector = json.dumps(spec.get("selector", {}))

            rec = session.scalar(
                select(K8sServiceRecord).where(
                    K8sServiceRecord.cluster_id == cluster_id,
                    K8sServiceRecord.namespace == s_ns,
                    K8sServiceRecord.name == s_name,
                )
            )
            if not rec:
                session.add(
                    K8sServiceRecord(
                        cluster_id=cluster_id,
                        namespace=s_ns,
                        name=s_name,
                        service_type=stype,
                        cluster_ip=cip,
                        ports_json=ports,
                        selector_json=selector,
                        created_at=now,
                    )
                )
            counts["services"] += 1

        # 7. Events (Store latest 50 events)
        for ev in raw_events[:50]:
            meta = ev.get("metadata", {})
            ev_name = meta.get("name")
            ev_ns = meta.get("namespace", "default")
            reason = ev.get("reason", "Unknown")
            msg = ev.get("message", "")
            etype = ev.get("type", "Normal")
            comp = ev.get("source", {}).get("component")
            count_val = ev.get("count", 1)

            session.add(
                K8sEventRecord(
                    cluster_id=cluster_id,
                    namespace=ev_ns,
                    name=ev_name,
                    event_type=etype,
                    reason=reason,
                    message=msg,
                    source_component=comp,
                    count=count_val,
                    created_at=now,
                )
            )
            counts["events"] += 1

    logger.info("Cluster sync completed successfully: %s", counts)
    return counts

