"""SQLAlchemy declarative models for document metadata registry and ingestion tracking.

Provides portable schema definitions compatible with both PostgreSQL and SQLite.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all persistent database models."""

    pass


class DocumentMetadataRecord(Base):
    """Persistent metadata record for a document in the knowledge base."""

    __tablename__ = "document_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(512), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    file_type: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    category: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    component: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    doc_type: Mapped[str] = mapped_column(String(64), nullable=False, default="runbook")
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    source_repository: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    spdx_license: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attribution: Mapped[str | None] = mapped_column(String(256), nullable=True)
    document_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="pending",
    )  # pending, indexing, indexed, failed, deletion_pending, deleted
    indexed_chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collection_name: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False,
        default="sre_copilot_v1",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_indexed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_doc_cat_status", "category", "document_status"),
        Index("idx_doc_source_col", "source", "collection_name"),
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert record to a serializable dictionary matching registry interface."""
        return {
            "document_id": self.document_id,
            "source": self.source,
            "title": self.title,
            "file_type": self.file_type,
            "content_hash": self.content_hash,
            "category": self.category,
            "component": self.component,
            "doc_type": self.doc_type,
            "source_url": self.source_url,
            "source_repository": self.source_repository,
            "source_version": self.source_version,
            "source_commit": self.source_commit,
            "spdx_license": self.spdx_license,
            "attribution": self.attribution,
            "status": self.document_status,
            "document_status": self.document_status,
            "chunk_count": self.indexed_chunk_count,
            "indexed_chunk_count": self.indexed_chunk_count,
            "collection_name": self.collection_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "last_indexed_at": self.last_indexed_at.isoformat() if self.last_indexed_at else None,
            "last_error": self.last_error,
        }


class IngestionRunRecord(Base):
    """Audit log record for corpus ingestion, synchronization, and deletion operations."""

    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False)  # ingest, sync, delete, reindex
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="in_progress",
    )  # in_progress, success, failed
    collection_name: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    successful_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_chunks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    def to_dict(self) -> dict[str, Any]:
        """Convert run record to dictionary."""
        return {
            "run_id": self.run_id,
            "operation_type": self.operation_type,
            "status": self.status,
            "collection_name": self.collection_name,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "successful_files": self.successful_files,
            "failed_files": self.failed_files,
            "total_chunks": self.total_chunks,
            "details": self.details,
            "error_message": self.error_message,
        }


class ApprovalAuditEventRecord(Base):
    """Persistent audit event log for SQL proposals, approval decisions, and execution outcomes."""

    __tablename__ = "approval_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    thread_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
    )  # proposed, approved, rejected, expired, executing, completed, failed
    sql_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sql_query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    dialect: Mapped[str] = mapped_column(String(32), nullable=False, default="sqlite")
    tables_used: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    actor: Mapped[str | None] = mapped_column(String(128), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    execution_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    execution_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    execution_outcome: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_audit_prop_time", "proposal_id", "event_timestamp"),
        Index("idx_audit_thread_time", "thread_id", "event_timestamp"),
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert audit event record to dictionary."""
        return {
            "id": self.id,
            "proposal_id": self.proposal_id,
            "thread_id": self.thread_id,
            "event_type": self.event_type,
            "sql_hash": self.sql_hash,
            "sql_query": self.sql_query,
            "dialect": self.dialect,
            "tables_used": self.tables_used,
            "actor": self.actor,
            "rejection_reason": self.rejection_reason,
            "event_timestamp": (
                self.event_timestamp.isoformat() if self.event_timestamp else None
            ),
            "execution_started_at": (
                self.execution_started_at.isoformat() if self.execution_started_at else None
            ),
            "execution_completed_at": (
                self.execution_completed_at.isoformat() if self.execution_completed_at else None
            ),
            "execution_outcome": self.execution_outcome,
        }


# ==============================================================================
# SRE Kubernetes & Operations Relational Models (Stage 2)
# ==============================================================================

class ClusterRecord(Base):
    """Cluster information and operational metadata."""

    __tablename__ = "clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    region: Mapped[str] = mapped_column(String(32), nullable=False, default="local")
    environment: Mapped[str] = mapped_column(String(16), nullable=False, default="development")
    k8s_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1.32")
    node_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    api_endpoint: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="Ready")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "region": self.region,
            "environment": self.environment,
            "k8s_version": self.k8s_version,
            "node_count": self.node_count,
            "api_endpoint": self.api_endpoint,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class NamespaceRecord(Base):
    """Kubernetes namespaces belonging to a cluster."""

    __tablename__ = "namespaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True, default="", server_default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="Active")
    labels_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "name": self.name,
            "status": self.status,
            "labels_json": self.labels_json,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class NodeRecord(Base):
    """Cluster worker and control-plane nodes."""

    __tablename__ = "nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True, default="", server_default="")
    instance_type: Mapped[str] = mapped_column(String(32), nullable=False, default="kind-node")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="Ready")
    cpu_cores: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    memory_gb: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    internal_ip: Mapped[str | None] = mapped_column(String(48), nullable=True)
    last_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "name": self.name,
            "instance_type": self.instance_type,
            "status": self.status,
            "cpu_cores": self.cpu_cores,
            "memory_gb": self.memory_gb,
            "internal_ip": self.internal_ip,
            "last_ready_at": self.last_ready_at.isoformat() if self.last_ready_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class DeploymentRecord(Base):
    """Kubernetes deployment history, versions, and replica counts."""

    __tablename__ = "deployments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), index=True, nullable=False, default="default")
    name: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True, default="", server_default="")
    service: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="latest")
    deployed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    deployed_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="succeeded")
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rolled_back: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ready_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    image: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "namespace": self.namespace,
            "name": self.name,
            "service": self.service,
            "version": self.version,
            "deployed_at": self.deployed_at.isoformat() if self.deployed_at else None,
            "deployed_by": self.deployed_by,
            "status": self.status,
            "duration_seconds": self.duration_seconds,
            "rolled_back": self.rolled_back,
            "replicas": self.replicas,
            "ready_replicas": self.ready_replicas,
            "image": self.image,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PodRecord(Base):
    """Kubernetes pods, current phase, IPs, restart counts, and status."""

    __tablename__ = "pods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    node_name: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    phase: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="Running")
    pod_ip: Mapped[str | None] = mapped_column(String(48), nullable=True)
    restart_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    labels_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_pod_ns_name", "namespace", "name"),
        Index("idx_pod_phase", "phase"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "namespace": self.namespace,
            "name": self.name,
            "node_name": self.node_name,
            "phase": self.phase,
            "pod_ip": self.pod_ip,
            "restart_count": self.restart_count,
            "labels_json": self.labels_json,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class K8sServiceRecord(Base):
    """Kubernetes services (ClusterIP, NodePort, LoadBalancer)."""

    __tablename__ = "k8s_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True, default="", server_default="")
    service_type: Mapped[str] = mapped_column(String(32), nullable=False, default="ClusterIP")
    cluster_ip: Mapped[str | None] = mapped_column(String(48), nullable=True)
    ports_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    selector_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "namespace": self.namespace,
            "name": self.name,
            "service_type": self.service_type,
            "cluster_ip": self.cluster_ip,
            "ports_json": self.ports_json,
            "selector_json": self.selector_json,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class K8sEventRecord(Base):
    """Kubernetes events captured from cluster API."""

    __tablename__ = "k8s_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Normal")
    reason: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source_component: Mapped[str | None] = mapped_column(String(64), nullable=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_event_ns_reason", "namespace", "reason"),
        Index("idx_event_created", "created_at"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "namespace": self.namespace,
            "name": self.name,
            "event_type": self.event_type,
            "reason": self.reason,
            "message": self.message,
            "source_component": self.source_component,
            "count": self.count,
            "first_timestamp": self.first_timestamp.isoformat() if self.first_timestamp else None,
            "last_timestamp": self.last_timestamp.isoformat() if self.last_timestamp else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ContainerLogMetadataRecord(Base):
    """Selected structured log metadata and incident snippets (not high-volume raw streams)."""

    __tablename__ = "container_log_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pod_name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    container_name: Mapped[str] = mapped_column(String(64), nullable=False, default="main")
    log_level: Mapped[str] = mapped_column(String(16), nullable=False, default="INFO")
    log_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    log_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    log_source: Mapped[str] = mapped_column(String(64), nullable=False, default="stdout")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_log_pod_ns", "pod_name", "namespace"),
        Index("idx_log_level", "log_level"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "pod_name": self.pod_name,
            "namespace": self.namespace,
            "container_name": self.container_name,
            "log_level": self.log_level,
            "log_snippet": self.log_snippet,
            "log_timestamp": self.log_timestamp.isoformat() if self.log_timestamp else None,
            "log_source": self.log_source,
            "error_code": self.error_code,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class IncidentRecord(Base):
    """Operational incident records, severity, root cause, and resolution status."""

    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    service: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(8), index=True, nullable=False, default="sev2")
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    root_cause_category: Mapped[str] = mapped_column(String(48), index=True, nullable=False, default="config_error")
    affected_resources: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    troubleshooting_actions: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="open")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    customer_impacting: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_incident_status_sev", "resolution_status", "severity"),
        Index("idx_incident_service", "service"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "service": self.service,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "root_cause_category": self.root_cause_category,
            "affected_resources": self.affected_resources,
            "troubleshooting_actions": self.troubleshooting_actions,
            "resolution_status": self.resolution_status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "duration_minutes": self.duration_minutes,
            "customer_impacting": self.customer_impacting,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SloBreachRecord(Base):
    """Service Level Objective (SLO) breaches."""

    __tablename__ = "slo_breaches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_id: Mapped[int] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="CASCADE"), index=True, nullable=False)
    service: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    slo_name: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    target_pct: Mapped[float] = mapped_column(Float, nullable=False)
    actual_pct: Mapped[float] = mapped_column(Float, nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cluster_id": self.cluster_id,
            "service": self.service,
            "slo_name": self.slo_name,
            "target_pct": self.target_pct,
            "actual_pct": self.actual_pct,
            "window_start": self.window_start.isoformat() if self.window_start else None,
            "window_end": self.window_end.isoformat() if self.window_end else None,
        }


class ConversationSessionRecord(Base):
    """User conversation sessions with SRE Copilot."""

    __tablename__ = "conversation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False, default="New Session")
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default_user")
    cluster_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("clusters.id", ondelete="SET NULL"), nullable=True)
    active_incident_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "title": self.title,
            "user_id": self.user_id,
            "cluster_id": self.cluster_id,
            "active_incident_id": self.active_incident_id,
            "metadata_json": self.metadata_json,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UserQueryRecord(Base):
    """History of user queries, Copilot-generated responses, feedback, and linked incidents."""

    __tablename__ = "user_queries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    thread_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    response_status: Mapped[str] = mapped_column(String(32), nullable=False, default="success")
    execution_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    related_incident_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("incidents.id", ondelete="SET NULL"), index=True, nullable=True)
    user_feedback: Mapped[str | None] = mapped_column(String(32), nullable=True)
    feedback_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_query_thread_time", "thread_id", "created_at"),
        Index("idx_query_incident", "related_incident_id"),
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "thread_id": self.thread_id,
            "question": self.question,
            "response": self.response,
            "response_status": self.response_status,
            "execution_time_ms": self.execution_time_ms,
            "model_used": self.model_used,
            "related_incident_id": self.related_incident_id,
            "user_feedback": self.user_feedback,
            "feedback_notes": self.feedback_notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


