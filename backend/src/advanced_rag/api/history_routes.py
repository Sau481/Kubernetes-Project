"""FastAPI router for query history, user feedback, and structured incidents."""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from advanced_rag.db.query_tracker import get_query_history, list_incidents, record_feedback
from advanced_rag.k8s.sync import sync_cluster_state

logger = logging.getLogger(__name__)

router = APIRouter(tags=["history"])


class FeedbackRequest(BaseModel):
    feedback: str = Field(description="Feedback rating, e.g. 'helpful', 'unhelpful', 'thumbs_up'")
    notes: Optional[str] = Field(None, description="Optional text feedback or explanation")


@router.get("/history")
def api_get_query_history(
    thread_id: Optional[str] = Query(None, description="Filter by conversation thread ID"),
    limit: int = Query(50, ge=1, le=200, description="Max records to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
) -> list[dict[str, Any]]:
    """Retrieve previous user queries and Copilot responses stored in PostgreSQL."""
    try:
        return get_query_history(thread_id=thread_id, limit=limit, offset=offset)
    except Exception as exc:
        logger.error("Failed to fetch query history: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/history/{query_id}/feedback")
def api_record_feedback(query_id: int, request: FeedbackRequest) -> dict[str, Any]:
    """Record user feedback on a previously generated Copilot response."""
    try:
        success = record_feedback(query_id, request.feedback, request.notes)
        if not success:
            raise HTTPException(status_code=404, detail=f"Query {query_id} not found")
        return {"status": "ok", "query_id": query_id, "feedback": request.feedback}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to save feedback: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/incidents")
def api_get_incidents(
    status: Optional[str] = Query(None, description="Filter by resolution status (open, investigating, resolved)"),
    severity: Optional[str] = Query(None, description="Filter by severity (sev1, sev2, sev3)"),
    limit: int = Query(50, ge=1, le=100),
) -> list[dict[str, Any]]:
    """List operational incidents and their root causes stored in PostgreSQL."""
    try:
        return list_incidents(status=status, severity=severity, limit=limit)
    except Exception as exc:
        logger.error("Failed to fetch incidents: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/k8s/sync")
def api_trigger_k8s_sync(
    cluster_name: str = Query("kind-rag-advanced", description="Name of Kubernetes cluster to sync"),
) -> dict[str, Any]:
    """Synchronize live Kubernetes nodes, pods, deployments, events, and incidents into PostgreSQL."""
    try:
        counts = sync_cluster_state(cluster_name=cluster_name)
        return {"status": "success", "cluster_name": cluster_name, "synced_resources": counts}
    except Exception as exc:
        logger.error("Failed to sync cluster: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

