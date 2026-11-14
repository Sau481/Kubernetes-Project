"""Read-only Kubernetes client for the Advanced RAG project.

Exposes helpers to list nodes, namespaces, pods, deployments, services,
events and fetch pod logs.
The kubeconfig is loaded lazily on first use so the rest of the app
starts normally even when no cluster is reachable.
"""

import logging
import os
from typing import Any, Dict, List, Optional

from kubernetes import client, config
from kubernetes.client import ApiException

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy singleton API clients
# ---------------------------------------------------------------------------
_core_v1: Optional[client.CoreV1Api] = None
_apps_v1: Optional[client.AppsV1Api] = None
_version_api: Optional[client.VersionApi] = None
_loaded: bool = False


def _ensure_loaded() -> None:
    """Load the kubeconfig once, on first call."""
    global _core_v1, _apps_v1, _version_api, _loaded
    if _loaded:
        return

    kube_path = os.getenv("KUBE_CONFIG_PATH")
    kube_ctx = os.getenv("KUBE_CONTEXT") or None

    try:
        if kube_path:
            if not os.path.exists(kube_path):
                raise FileNotFoundError(f"Kubeconfig not found at {kube_path}")
            config.load_kube_config(config_file=kube_path, context=kube_ctx)
        else:
            try:
                config.load_incluster_config()
            except config.ConfigException:
                config.load_kube_config(context=kube_ctx)

        _core_v1 = client.CoreV1Api()
        _apps_v1 = client.AppsV1Api()
        _version_api = client.VersionApi()
        _loaded = True
        logger.info("Kubernetes client initialised (context=%s)", kube_ctx or "default")
    except Exception as exc:
        logger.error("Failed to load Kubernetes config: %s", exc)
        raise RuntimeError(
            f"Cannot connect to Kubernetes cluster: {exc}. "
            "Check KUBE_CONFIG_PATH and KUBE_CONTEXT in .env"
        ) from exc


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _serialize(obj: Any) -> Dict[str, Any]:
    """Turn a kubernetes model into a JSON-safe dict (drops None values)."""
    api = client.ApiClient()
    raw = api.sanitize_for_serialization(obj)
    return {k: v for k, v in raw.items() if v is not None}


# ---------------------------------------------------------------------------
# Public read-only API
# ---------------------------------------------------------------------------

def get_cluster_version() -> str:
    """Return the Kubernetes cluster git version string (e.g., v1.32.2)."""
    _ensure_loaded()
    try:
        v = _version_api.get_code()
        return v.git_version or "unknown"
    except Exception as exc:
        logger.warning("Could not fetch cluster version: %s", exc)
        return "v1.32.0"


def list_nodes() -> List[Dict[str, Any]]:
    """List cluster nodes with capacity, roles, and status."""
    _ensure_loaded()
    try:
        resp = _core_v1.list_node()
        return [_serialize(n) for n in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list nodes: {exc}") from exc


def list_namespaces() -> List[Dict[str, Any]]:
    """List all namespaces in the cluster."""
    _ensure_loaded()
    try:
        resp = _core_v1.list_namespace()
        return [_serialize(ns) for ns in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list namespaces: {exc}") from exc


def list_pods(namespace: Optional[str] = None) -> List[Dict[str, Any]]:
    """List pods, optionally filtered by *namespace*."""
    _ensure_loaded()
    try:
        if namespace:
            resp = _core_v1.list_namespaced_pod(namespace)
        else:
            resp = _core_v1.list_pod_for_all_namespaces()
        return [_serialize(p) for p in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list pods: {exc}") from exc


def list_deployments(namespace: Optional[str] = None) -> List[Dict[str, Any]]:
    """List deployments, optionally filtered by *namespace*."""
    _ensure_loaded()
    try:
        if namespace:
            resp = _apps_v1.list_namespaced_deployment(namespace)
        else:
            resp = _apps_v1.list_deployment_for_all_namespaces()
        return [_serialize(d) for d in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list deployments: {exc}") from exc


def list_services(namespace: Optional[str] = None) -> List[Dict[str, Any]]:
    """List Kubernetes services, optionally filtered by *namespace*."""
    _ensure_loaded()
    try:
        if namespace:
            resp = _core_v1.list_namespaced_service(namespace)
        else:
            resp = _core_v1.list_service_for_all_namespaces()
        return [_serialize(s) for s in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list services: {exc}") from exc


def list_events(namespace: Optional[str] = None) -> List[Dict[str, Any]]:
    """List recent cluster events, optionally filtered by *namespace*."""
    _ensure_loaded()
    try:
        if namespace:
            resp = _core_v1.list_namespaced_event(namespace)
        else:
            resp = _core_v1.list_event_for_all_namespaces()
        return [_serialize(e) for e in resp.items]
    except ApiException as exc:
        raise RuntimeError(f"Failed to list events: {exc}") from exc


def get_pod_logs(
    pod_name: str,
    namespace: str,
    tail_lines: Optional[int] = None,
    container: Optional[str] = None,
    previous: bool = False,
) -> str:
    """Return the last *tail_lines* of a pod's log (read-only).

    If *previous* is True, returns logs from the previous instance of the container.
    Defaults to ``KUBE_LOG_TAIL_LINES`` from the environment (200).
    """
    _ensure_loaded()
    if tail_lines is None:
        tail_lines = int(os.getenv("KUBE_LOG_TAIL_LINES", "200"))
    try:
        log_text = _core_v1.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=tail_lines,
            container=container,
            previous=previous,
        )
        return log_text or ""
    except ApiException as exc:
        raise RuntimeError(
            f"Failed to fetch logs for {namespace}/{pod_name}: {exc}"
        ) from exc


def get_pod(name: str, namespace: str) -> Optional[Dict[str, Any]]:
    """Get a single pod by name and namespace."""
    _ensure_loaded()
    try:
        pod = _core_v1.read_namespaced_pod(name=name, namespace=namespace)
        return _serialize(pod)
    except ApiException as exc:
        if exc.status == 404:
            return None
        raise RuntimeError(f"Failed to read pod {namespace}/{name}: {exc}") from exc


def get_deployment(name: str, namespace: str) -> Optional[Dict[str, Any]]:
    """Get a single deployment by name and namespace."""
    _ensure_loaded()
    try:
        dep = _apps_v1.read_namespaced_deployment(name=name, namespace=namespace)
        return _serialize(dep)
    except ApiException as exc:
        if exc.status == 404:
            return None
        raise RuntimeError(f"Failed to read deployment {namespace}/{name}: {exc}") from exc


def get_service(name: str, namespace: str) -> Optional[Dict[str, Any]]:
    """Get a single service by name and namespace."""
    _ensure_loaded()
    try:
        svc = _core_v1.read_namespaced_service(name=name, namespace=namespace)
        return _serialize(svc)
    except ApiException as exc:
        if exc.status == 404:
            return None
        raise RuntimeError(f"Failed to read service {namespace}/{name}: {exc}") from exc


def get_node(name: str) -> Optional[Dict[str, Any]]:
    """Get a single node by name."""
    _ensure_loaded()
    try:
        node = _core_v1.read_node(name=name)
        return _serialize(node)
    except ApiException as exc:
        if exc.status == 404:
            return None
        raise RuntimeError(f"Failed to read node {name}: {exc}") from exc
