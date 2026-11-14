"""Query tracking, history management, and incident linkage for SRE Copilot.

Persists user queries and Copilot responses to PostgreSQL, maintains conversation
sessions, auto-links relevant incidents, and handles user feedback.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select, update

from advanced_rag.db.models import ConversationSessionRecord, IncidentRecord, UserQueryRecord
from advanced_rag.db.session import get_db_session

logger = logging.getLogger(__name__)


def find_matching_incident_id(session, text_to_check: str) -> int | None:
    """Detect if query or response mentions an active incident or affected service."""
    if not text_to_check:
        return None

    incidents = session.scalars(
        select(IncidentRecord).order_by(desc(IncidentRecord.created_at)).limit(20)
    ).all()

    lower_text = text_to_check.lower()
    for inc in incidents:
        # Check service name (if at least 3 chars)
        if len(inc.service) >= 3 and inc.service.lower() in lower_text:
            return inc.id
        # Check incident title keywords
        keywords = [w.lower() for w in re.split(r"[ /_-]+", inc.title) if len(w) >= 4]
        if any(kw in lower_text for kw in keywords):
            return inc.id
        # Check affected resources
        if inc.affected_resources:
            for res in [w.lower() for w in re.split(r'[ "\',\[\]/]+', inc.affected_resources) if len(w) >= 4]:
                if res in lower_text:
                    return inc.id

    return None


def record_query(
    question: str,
    response: str,
    thread_id: str | None = None,
    execution_time_ms: float = 0.0,
    response_status: str = "success",
    model_used: str | None = None,
) -> int | None:
    """Record user question and Copilot answer into PostgreSQL."""
    try:
        now = datetime.now(timezone.utc)
        safe_thread = thread_id or "default"

        with get_db_session() as session:
            # 1. Ensure conversation session exists
            conv = session.scalar(
                select(ConversationSessionRecord).where(
                    ConversationSessionRecord.session_id == safe_thread
                )
            )
            if not conv:
                conv = ConversationSessionRecord(
                    session_id=safe_thread,
                    title=question[:60] if question else "New Session",
                    user_id="default_user",
                    created_at=now,
                    updated_at=now,
                )
                session.add(conv)
                session.flush()
            else:
                conv.updated_at = now

            # 2. Link relevant incident
            incident_id = find_matching_incident_id(session, f"{question} {response}")
            if incident_id and not conv.active_incident_id:
                conv.active_incident_id = incident_id

            # 3. Create user query record
            query_rec = UserQueryRecord(
                session_id=conv.session_id,
                thread_id=safe_thread,
                question=question,
                response=response,
                response_status=response_status,
                execution_time_ms=execution_time_ms,
                model_used=model_used,
                related_incident_id=incident_id,
                created_at=now,
            )
            session.add(query_rec)
            session.flush()
            return query_rec.id
    except Exception as exc:
        logger.warning("Failed to record query to PostgreSQL history: %s", exc)
        return None


def get_query_history(
    thread_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Retrieve previous user queries and Copilot responses."""
    with get_db_session() as session:
        stmt = select(UserQueryRecord).order_by(desc(UserQueryRecord.created_at))
        if thread_id:
            stmt = stmt.where(UserQueryRecord.thread_id == thread_id)
        stmt = stmt.limit(limit).offset(offset)

        records = session.scalars(stmt).all()
        result = []
        for r in records:
            d = r.to_dict()
            # If linked to incident, include incident title & severity
            if r.related_incident_id:
                inc = session.scalar(
                    select(IncidentRecord).where(IncidentRecord.id == r.related_incident_id)
                )
                if inc:
                    d["incident_title"] = inc.title
                    d["incident_severity"] = inc.severity
                    d["incident_status"] = inc.resolution_status
            result.append(d)
        return result


def record_feedback(
    query_id: int,
    feedback: str,
    notes: str | None = None,
) -> bool:
    """Save user feedback (e.g., 'helpful', 'unhelpful') on a previous query."""
    with get_db_session() as session:
        stmt = (
            update(UserQueryRecord)
            .where(UserQueryRecord.id == query_id)
            .values(user_feedback=feedback, feedback_notes=notes)
        )
        res = session.execute(stmt)
        return res.rowcount > 0


def list_incidents(
    status: str | None = None,
    severity: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List structured incidents stored in PostgreSQL."""
    with get_db_session() as session:
        stmt = select(IncidentRecord).order_by(desc(IncidentRecord.created_at))
        if status:
            stmt = stmt.where(IncidentRecord.resolution_status == status)
        if severity:
            stmt = stmt.where(IncidentRecord.severity == severity)
        stmt = stmt.limit(limit)
        return [inc.to_dict() for inc in session.scalars(stmt).all()]

