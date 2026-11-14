"""Migration for Kubernetes SRE Copilot structured relational tables.

Revision ID: 003_sre_k8s_tables
Revises: 002_approval_audit
Create Date: 2026-11-13 18:00:00.000000

Creates:
- clusters
- namespaces
- nodes
- deployments
- pods
- k8s_services
- k8s_events
- container_log_metadata
- incidents
- slo_breaches
- conversation_sessions
- user_queries
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "003_sre_k8s_tables"
down_revision: Union[str, None] = "002_approval_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = inspector.get_table_names()

    # 1. clusters
    if "clusters" not in existing_tables:
        op.create_table(
            "clusters",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("region", sa.String(length=32), server_default="local", nullable=False),
            sa.Column("environment", sa.String(length=16), server_default="development", nullable=False),
            sa.Column("k8s_version", sa.String(length=16), server_default="1.32", nullable=False),
            sa.Column("node_count", sa.Integer(), server_default="1", nullable=False),
            sa.Column("api_endpoint", sa.String(length=256), nullable=True),
            sa.Column("status", sa.String(length=16), server_default="Ready", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_clusters_name", "clusters", ["name"], unique=True)

    # 2. namespaces
    if "namespaces" not in existing_tables:
        op.create_table(
            "namespaces",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=16), server_default="Active", nullable=False),
            sa.Column("labels_json", sa.Text(), server_default="{}", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_namespaces_cluster_id", "namespaces", ["cluster_id"], unique=False)
        op.create_index("ix_namespaces_name", "namespaces", ["name"], unique=False)

    # 3. nodes
    if "nodes" not in existing_tables:
        op.create_table(
            "nodes",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("instance_type", sa.String(length=32), server_default="kind-node", nullable=False),
            sa.Column("status", sa.String(length=16), server_default="Ready", nullable=False),
            sa.Column("cpu_cores", sa.Integer(), server_default="2", nullable=False),
            sa.Column("memory_gb", sa.Integer(), server_default="4", nullable=False),
            sa.Column("internal_ip", sa.String(length=48), nullable=True),
            sa.Column("last_ready_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_nodes_cluster_id", "nodes", ["cluster_id"], unique=False)
        op.create_index("ix_nodes_name", "nodes", ["name"], unique=False)

    # 4. deployments
    if "deployments" not in existing_tables:
        op.create_table(
            "deployments",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("namespace", sa.String(length=64), server_default="default", nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("service", sa.String(length=64), nullable=False),
            sa.Column("version", sa.String(length=32), server_default="latest", nullable=False),
            sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("deployed_by", sa.String(length=64), server_default="system", nullable=False),
            sa.Column("status", sa.String(length=16), server_default="succeeded", nullable=False),
            sa.Column("duration_seconds", sa.Integer(), server_default="0", nullable=False),
            sa.Column("rolled_back", sa.Integer(), server_default="0", nullable=False),
            sa.Column("replicas", sa.Integer(), server_default="1", nullable=False),
            sa.Column("ready_replicas", sa.Integer(), server_default="1", nullable=False),
            sa.Column("image", sa.String(length=256), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_deployments_cluster_id", "deployments", ["cluster_id"], unique=False)
        op.create_index("ix_deployments_namespace", "deployments", ["namespace"], unique=False)
        op.create_index("ix_deployments_name", "deployments", ["name"], unique=False)
        op.create_index("ix_deployments_service", "deployments", ["service"], unique=False)

    # 5. pods
    if "pods" not in existing_tables:
        op.create_table(
            "pods",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("namespace", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("node_name", sa.String(length=64), nullable=True),
            sa.Column("phase", sa.String(length=32), server_default="Running", nullable=False),
            sa.Column("pod_ip", sa.String(length=48), nullable=True),
            sa.Column("restart_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("labels_json", sa.Text(), server_default="{}", nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_pods_cluster_id", "pods", ["cluster_id"], unique=False)
        op.create_index("ix_pods_namespace", "pods", ["namespace"], unique=False)
        op.create_index("ix_pods_name", "pods", ["name"], unique=False)
        op.create_index("ix_pods_phase", "pods", ["phase"], unique=False)
        op.create_index("idx_pod_ns_name", "pods", ["namespace", "name"])

    # 6. k8s_services
    if "k8s_services" not in existing_tables:
        op.create_table(
            "k8s_services",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("namespace", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("service_type", sa.String(length=32), server_default="ClusterIP", nullable=False),
            sa.Column("cluster_ip", sa.String(length=48), nullable=True),
            sa.Column("ports_json", sa.Text(), server_default="[]", nullable=False),
            sa.Column("selector_json", sa.Text(), server_default="{}", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_k8s_services_cluster_id", "k8s_services", ["cluster_id"], unique=False)
        op.create_index("ix_k8s_services_namespace", "k8s_services", ["namespace"], unique=False)
        op.create_index("ix_k8s_services_name", "k8s_services", ["name"], unique=False)

    # 7. k8s_events
    if "k8s_events" not in existing_tables:
        op.create_table(
            "k8s_events",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("namespace", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=True),
            sa.Column("event_type", sa.String(length=16), server_default="Normal", nullable=False),
            sa.Column("reason", sa.String(length=64), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("source_component", sa.String(length=64), nullable=True),
            sa.Column("count", sa.Integer(), server_default="1", nullable=False),
            sa.Column("first_timestamp", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_timestamp", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_k8s_events_cluster_id", "k8s_events", ["cluster_id"], unique=False)
        op.create_index("ix_k8s_events_namespace", "k8s_events", ["namespace"], unique=False)
        op.create_index("ix_k8s_events_reason", "k8s_events", ["reason"], unique=False)
        op.create_index("idx_event_ns_reason", "k8s_events", ["namespace", "reason"])

    # 8. container_log_metadata
    if "container_log_metadata" not in existing_tables:
        op.create_table(
            "container_log_metadata",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("pod_name", sa.String(length=128), nullable=False),
            sa.Column("namespace", sa.String(length=64), nullable=False),
            sa.Column("container_name", sa.String(length=64), server_default="main", nullable=False),
            sa.Column("log_level", sa.String(length=16), server_default="INFO", nullable=False),
            sa.Column("log_snippet", sa.Text(), nullable=False),
            sa.Column("log_timestamp", sa.DateTime(timezone=True), nullable=True),
            sa.Column("log_source", sa.String(length=64), server_default="stdout", nullable=False),
            sa.Column("error_code", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_container_log_metadata_pod_name", "container_log_metadata", ["pod_name"], unique=False)
        op.create_index("ix_container_log_metadata_namespace", "container_log_metadata", ["namespace"], unique=False)
        op.create_index("ix_container_log_metadata_log_level", "container_log_metadata", ["log_level"], unique=False)

    # 9. incidents
    if "incidents" not in existing_tables:
        op.create_table(
            "incidents",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("service", sa.String(length=64), nullable=False),
            sa.Column("severity", sa.String(length=8), server_default="sev2", nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("root_cause_category", sa.String(length=48), server_default="config_error", nullable=False),
            sa.Column("affected_resources", sa.Text(), server_default="[]", nullable=False),
            sa.Column("troubleshooting_actions", sa.Text(), nullable=True),
            sa.Column("resolution_status", sa.String(length=32), server_default="open", nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("duration_minutes", sa.Integer(), nullable=True),
            sa.Column("customer_impacting", sa.Integer(), server_default="0", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_incidents_cluster_id", "incidents", ["cluster_id"], unique=False)
        op.create_index("ix_incidents_service", "incidents", ["service"], unique=False)
        op.create_index("ix_incidents_severity", "incidents", ["severity"], unique=False)
        op.create_index("ix_incidents_title", "incidents", ["title"], unique=False)
        op.create_index("ix_incidents_resolution_status", "incidents", ["resolution_status"], unique=False)
        op.create_index("idx_incident_status_sev", "incidents", ["resolution_status", "severity"])

    # 10. slo_breaches
    if "slo_breaches" not in existing_tables:
        op.create_table(
            "slo_breaches",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="CASCADE"), nullable=False),
            sa.Column("service", sa.String(length=64), nullable=False),
            sa.Column("slo_name", sa.String(length=48), nullable=False),
            sa.Column("target_pct", sa.Float(), nullable=False),
            sa.Column("actual_pct", sa.Float(), nullable=False),
            sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
            sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_slo_breaches_cluster_id", "slo_breaches", ["cluster_id"], unique=False)
        op.create_index("ix_slo_breaches_service", "slo_breaches", ["service"], unique=False)
        op.create_index("ix_slo_breaches_slo_name", "slo_breaches", ["slo_name"], unique=False)

    # 11. conversation_sessions
    if "conversation_sessions" not in existing_tables:
        op.create_table(
            "conversation_sessions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("session_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=256), server_default="New Session", nullable=False),
            sa.Column("user_id", sa.String(length=64), server_default="default_user", nullable=False),
            sa.Column("cluster_id", sa.Integer(), sa.ForeignKey("clusters.id", ondelete="SET NULL"), nullable=True),
            sa.Column("active_incident_id", sa.Integer(), sa.ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("metadata_json", sa.Text(), server_default="{}", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_conversation_sessions_session_id", "conversation_sessions", ["session_id"], unique=True)

    # 12. user_queries
    if "user_queries" not in existing_tables:
        op.create_table(
            "user_queries",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("session_id", sa.String(length=64), nullable=True),
            sa.Column("thread_id", sa.String(length=64), nullable=True),
            sa.Column("question", sa.Text(), nullable=False),
            sa.Column("response", sa.Text(), nullable=False),
            sa.Column("response_status", sa.String(length=32), server_default="success", nullable=False),
            sa.Column("execution_time_ms", sa.Float(), server_default="0.0", nullable=False),
            sa.Column("model_used", sa.String(length=64), nullable=True),
            sa.Column("related_incident_id", sa.Integer(), sa.ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("user_feedback", sa.String(length=32), nullable=True),
            sa.Column("feedback_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_user_queries_session_id", "user_queries", ["session_id"], unique=False)
        op.create_index("ix_user_queries_thread_id", "user_queries", ["thread_id"], unique=False)
        op.create_index("ix_user_queries_related_incident_id", "user_queries", ["related_incident_id"], unique=False)
        op.create_index("idx_query_thread_time", "user_queries", ["thread_id", "created_at"])


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = inspector.get_table_names()

    drop_order = [
        "user_queries", "conversation_sessions", "slo_breaches", "incidents",
        "container_log_metadata", "k8s_events", "k8s_services", "pods",
        "deployments", "nodes", "namespaces", "clusters",
    ]
    for tbl in drop_order:
        if tbl in existing_tables:
            op.drop_table(tbl)

