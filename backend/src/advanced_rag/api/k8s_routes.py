"""FastAPI router – read-only Kubernetes endpoints.

All endpoints are GET-only and call list / read operations.
No create, update, delete or patch is ever issued.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Any, Dict, List, Optional

from advanced_rag.k8s import client as k8s

router = APIRouter(prefix="/k8s", tags=["kubernetes"])


# ---- Cluster summary (single call) ----------------------------------

@router.get("/summary")
def api_cluster_summary(namespace: Optional[str] = Query(None)):
    """Quick overview: node count, pod count, deployment count, recent events."""
    try:
        pods = k8s.list_pods(namespace)
        deployments = k8s.list_deployments(namespace)
        events = k8s.list_events(namespace)

        pod_summary = []
        for p in pods:
            meta = p.get("metadata", {})
            status = p.get("status", {})
            pod_summary.append({
                "name": meta.get("name"),
                "namespace": meta.get("namespace"),
                "phase": status.get("phase"),
            })

        deploy_summary = []
        for d in deployments:
            meta = d.get("metadata", {})
            spec = d.get("spec", {})
            st = d.get("status", {})
            deploy_summary.append({
                "name": meta.get("name"),
                "namespace": meta.get("namespace"),
                "replicas": spec.get("replicas"),
                "ready_replicas": st.get("readyReplicas", 0),
            })

        recent_events = []
        for e in sorted(events, key=lambda x: x.get("metadata", {}).get("creationTimestamp", ""), reverse=True)[:10]:
            recent_events.append({
                "type": e.get("type"),
                "reason": e.get("reason"),
                "message": e.get("message"),
                "namespace": e.get("metadata", {}).get("namespace"),
                "timestamp": e.get("metadata", {}).get("creationTimestamp"),
            })

        return {
            "total_pods": len(pods),
            "total_deployments": len(deployments),
            "total_events": len(events),
            "pods": pod_summary,
            "deployments": deploy_summary,
            "recent_events": recent_events,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---- Individual resource endpoints ----------------------------------

@router.get("/pods", response_model=List[Dict[str, Any]])
def api_list_pods(namespace: Optional[str] = Query(None)):
    try:
        return k8s.list_pods(namespace)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/deployments", response_model=List[Dict[str, Any]])
def api_list_deployments(namespace: Optional[str] = Query(None)):
    try:
        return k8s.list_deployments(namespace)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/events", response_model=List[Dict[str, Any]])
def api_list_events(namespace: Optional[str] = Query(None)):
    try:
        return k8s.list_events(namespace)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/pods/{namespace}/{pod_name}/logs", response_model=str)
def api_get_pod_logs(
    namespace: str,
    pod_name: str,
    tail: Optional[int] = Query(None, description="Number of log lines (default: KUBE_LOG_TAIL_LINES)"),
):
    try:
        return k8s.get_pod_logs(pod_name, namespace, tail_lines=tail)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
