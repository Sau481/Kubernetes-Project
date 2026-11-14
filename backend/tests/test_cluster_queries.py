"""Comprehensive test suite for Kubernetes cluster queries and SRE Copilot telemetry.

Includes realistic cluster queries users ask in production environments:
- Pod crash & back-off triage (CrashLoopBackOff, ImagePullBackOff, OOMKilled)
- Live container states, restart counts, exit codes, and logs (--previous)
- Warning event analysis and cluster-wide health scans
- PostgreSQL incident linkage and historical query tracking
- 9-part structured SRE Root Cause Analysis (RCA) prompt enforcement
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from advanced_rag.intent import QueryCategory, classify_query
from advanced_rag.graph.nodes import build_diagnostic_fallback_answer, route_node
from advanced_rag.k8s.diagnostics import (
    LiveDiagnosticsResult,
    LiveResourceDetail,
    OperationalQueryInfo,
    build_diagnostic_chunks,
    identify_operational_intent,
    inspect_pod_deep,
    retrieve_live_diagnostics,
)
from advanced_rag.models import Chunk, RetrievedChunk, Route

# ==============================================================================
# Master Catalogue of Realistic Cluster Queries Users Can Ask
# ==============================================================================
CLUSTER_USER_QUERIES = {
    # 1. Pod Failure & Crash Investigations
    "crashloop_specific": "Why is crashloop-demo pod failing in fault-lab namespace?",
    "oomkilled_specific": "Why did oomkill-demo pod terminate with exit code 137 in fault-lab?",
    "imagepull_specific": "Why is imagepull-demo stuck in ImagePullBackOff or ErrImagePull?",
    "backend_restarting": "Why is backend-service restarting repeatedly in default namespace?",
    "postgres_inspection": "Inspect postgres-0 in database namespace and show health status",

    # 2. Cluster-Wide Diagnostic & Health Scans
    "scan_crashloop_pods": "What pods are in CrashLoopBackOff across the cluster?",
    "scan_degraded_workloads": "Show all pods failing, restarting, or not ready in fault-lab",
    "scan_high_restarts": "Which pods have high restart counts in the last hour?",
    "scan_oom_failures": "Are any pods currently OOMKilled across any namespace?",
    "cluster_node_health": "Check node status and verify if all worker nodes are Ready",

    # 3. Container Logs & Deep Diagnostics
    "inspect_crashed_logs": "Show previous crashed container logs for crashloop-demo",
    "inspect_resource_limits": "What are the CPU and memory limits configured for oomkill-demo?",
    "inspect_container_image": "What image tag and entrypoint command is crashloop-demo running?",

    # 4. Cluster Events & Scheduling Issues
    "warning_events_namespace": "Show recent warning events in fault-lab namespace",
    "backoff_events_pod": "Why is the kubelet emitting BackOff restart events for crashloop-demo?",
    "unschedulable_pods": "Why are pods pending and failing to schedule in fault-lab?",
    "node_pressure": "Is worker node experiencing MemoryPressure or DiskPressure?",

    # 5. Service, Networking & Storage Inquiries
    "dns_resolution_issue": "Check if coredns pods in kube-system are running and healthy",
    "service_endpoints": "Inspect postgres service in database namespace and verify endpoints",
    "deployment_rollout": "Why is the backend deployment failing to progress its replica count?",
    "config_mount_error": "Why is pod failing with CreateContainerConfigError in default namespace?",
    "pvc_mount_issue": "Why is volume failing to attach or mount for database workload?",

    # 6. Incident & PostgreSQL Operations Queries
    "active_incidents": "Show all active SEV1 and SEV2 incidents recorded for fault-lab",
    "historical_resolutions": "What was the root cause and troubleshooting action for incident #46?",
    "crashloop_resolution": "What was the previous resolution for CrashLoopBackOff in fault-lab?",
}


class TestClusterQueries(unittest.TestCase):
    """Test suite covering user queries related to live Kubernetes clusters and SRE Copilot."""

    # --------------------------------------------------------------------------
    # 1. User Query Intent & Target Resource Identification
    # --------------------------------------------------------------------------

    def test_pod_crash_query_intent(self):
        """User asks why a specific pod is failing in a specific namespace."""
        query = CLUSTER_USER_QUERIES["crashloop_specific"]
        info = identify_operational_intent(query)

        self.assertTrue(info.is_operational)
        self.assertEqual(info.resource_name, "crashloop-demo")
        self.assertEqual(info.namespace, "fault-lab")
        self.assertEqual(info.resource_type, "pod")
        self.assertIn("crash", info.symptoms)

    def test_oomkilled_query_intent(self):
        """User asks about exit code 137 / OOMKilled pod."""
        query = CLUSTER_USER_QUERIES["oomkilled_specific"]
        info = identify_operational_intent(query)

        self.assertTrue(info.is_operational)
        self.assertEqual(info.resource_name, "oomkill-demo")
        self.assertEqual(info.namespace, "fault-lab")
        self.assertTrue(any(s in info.symptoms for s in ("oom", "exit code", "terminate")))

    def test_imagepull_query_intent(self):
        """User asks about ImagePullBackOff failure."""
        query = CLUSTER_USER_QUERIES["imagepull_specific"]
        info = identify_operational_intent(query)

        self.assertTrue(info.is_operational)
        self.assertEqual(info.resource_name, "imagepull-demo")
        self.assertTrue(any("imagepull" in s for s in info.symptoms))

    def test_cluster_scan_queries_intent(self):
        """User asks to scan all degraded or crashlooping pods cluster-wide."""
        queries = [
            CLUSTER_USER_QUERIES["scan_crashloop_pods"],
            CLUSTER_USER_QUERIES["scan_degraded_workloads"],
            CLUSTER_USER_QUERIES["scan_high_restarts"],
            CLUSTER_USER_QUERIES["scan_oom_failures"],
        ]
        for q in queries:
            with self.subTest(query=q):
                info = identify_operational_intent(q)
                self.assertTrue(info.is_operational)
                self.assertTrue(info.scan_all_degraded or info.resource_name is not None)

    def test_database_and_backend_query_intent(self):
        """User asks about core application services (postgres, backend)."""
        info_pg = identify_operational_intent(CLUSTER_USER_QUERIES["postgres_inspection"])
        self.assertTrue(info_pg.is_operational)
        self.assertEqual(info_pg.namespace, "database")

        info_backend = identify_operational_intent(CLUSTER_USER_QUERIES["backend_restarting"])
        self.assertTrue(info_backend.is_operational)
        self.assertEqual(info_backend.namespace, "default")

    def test_node_and_infrastructure_queries_intent(self):
        """User asks about node pressure, capacity, and cluster-level health."""
        info_node = identify_operational_intent(CLUSTER_USER_QUERIES["cluster_node_health"])
        self.assertTrue(info_node.is_operational)
        self.assertEqual(info_node.resource_type, "node")

        info_pressure = identify_operational_intent(CLUSTER_USER_QUERIES["node_pressure"])
        self.assertTrue(info_pressure.is_operational)
        self.assertEqual(info_pressure.resource_type, "node")

    def test_networking_and_service_queries_intent(self):
        """User asks about CoreDNS, service endpoints, and network status."""
        info_dns = identify_operational_intent(CLUSTER_USER_QUERIES["dns_resolution_issue"])
        self.assertTrue(info_dns.is_operational)
        self.assertEqual(info_dns.namespace, "kube-system")

        info_svc = identify_operational_intent(CLUSTER_USER_QUERIES["service_endpoints"])
        self.assertTrue(info_svc.is_operational)
        self.assertEqual(info_svc.namespace, "database")
        self.assertEqual(info_svc.resource_type, "service")

    def test_scheduling_and_rollout_queries_intent(self):
        """User asks about pod scheduling, deployment progression, and container config issues."""
        info_sched = identify_operational_intent(CLUSTER_USER_QUERIES["unschedulable_pods"])
        self.assertTrue(info_sched.is_operational)
        self.assertEqual(info_sched.namespace, "fault-lab")
        self.assertTrue(any(s in info_sched.symptoms for s in ("pending", "failing")))

        info_deploy = identify_operational_intent(CLUSTER_USER_QUERIES["deployment_rollout"])
        self.assertTrue(info_deploy.is_operational)
        self.assertEqual(info_deploy.resource_type, "deployment")

        info_cfg = identify_operational_intent(CLUSTER_USER_QUERIES["config_mount_error"])
        self.assertTrue(info_cfg.is_operational)
        self.assertEqual(info_cfg.namespace, "default")

    # --------------------------------------------------------------------------
    # 2. Deep Container Inspection & Live Telemetry
    # --------------------------------------------------------------------------

    def test_deep_inspection_of_crashloop_pod(self):
        """Test extraction of container states, exit codes, and logs for a crashing workload."""
        mock_pod = {
            "metadata": {
                "name": "crashloop-demo",
                "namespace": "fault-lab",
                "uid": "pod-uid-001",
            },
            "spec": {
                "nodeName": "rag-advanced-worker",
                "containers": [
                    {
                        "name": "crash-container",
                        "image": "busybox:1.36",
                        "resources": {
                            "limits": {"memory": "64Mi", "cpu": "200m"},
                            "requests": {"memory": "32Mi", "cpu": "100m"},
                        },
                    }
                ],
            },
            "status": {
                "phase": "Running",
                "podIP": "10.244.1.6",
                "hostIP": "172.18.0.3",
                "startTime": "2026-11-14T10:00:00Z",
                "conditions": [{"type": "Ready", "status": "False"}],
                "containerStatuses": [
                    {
                        "name": "crash-container",
                        "restartCount": 33,
                        "state": {
                            "waiting": {
                                "reason": "CrashLoopBackOff",
                                "message": "back-off 5m0s restarting failed container",
                            }
                        },
                        "lastState": {
                            "terminated": {
                                "reason": "Error",
                                "exitCode": 1,
                                "message": "Command failed",
                            }
                        },
                    }
                ],
            },
        }

        with patch("advanced_rag.k8s.client.get_pod_logs") as mock_logs, \
             patch("advanced_rag.k8s.client.list_events") as mock_events:
            mock_logs.side_effect = lambda name, ns, tail_lines, previous=False: (
                "Application crashed!\n" if previous else "Application starting...\n"
            )
            mock_events.return_value = [
                {
                    "type": "Warning",
                    "reason": "BackOff",
                    "message": "Back-off restarting failed container",
                    "count": 610,
                    "involvedObject": {"name": "crashloop-demo"},
                }
            ]

            detail = inspect_pod_deep(mock_pod, "fault-lab")

            self.assertEqual(detail.name, "crashloop-demo")
            self.assertEqual(detail.namespace, "fault-lab")
            self.assertEqual(detail.restart_count, 33)
            self.assertFalse(detail.ready)
            self.assertIn("CrashLoopBackOff", detail.termination_reasons)
            self.assertIn(1, detail.exit_codes)
            self.assertEqual(detail.resource_limits["crash-container"]["memory"], "64Mi")
            self.assertIn("Application starting", detail.current_logs)
            self.assertIn("Application crashed", detail.previous_logs)
            self.assertEqual(len(detail.events), 1)

    def test_deep_inspection_of_oomkilled_pod(self):
        """Test inspection of OOMKilled container (exit code 137)."""
        mock_pod = {
            "metadata": {"name": "oomkill-demo", "namespace": "fault-lab"},
            "spec": {
                "nodeName": "rag-advanced-worker",
                "containers": [
                    {
                        "name": "mem-hog",
                        "image": "polars/polars:latest",
                        "resources": {"limits": {"memory": "128Mi"}},
                    }
                ],
            },
            "status": {
                "phase": "Running",
                "containerStatuses": [
                    {
                        "name": "mem-hog",
                        "restartCount": 8,
                        "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                        "lastState": {
                            "terminated": {
                                "reason": "OOMKilled",
                                "exitCode": 137,
                                "message": "Container exceeded memory limit of 128Mi",
                            }
                        },
                    }
                ],
            },
        }

        with patch("advanced_rag.k8s.client.get_pod_logs") as mock_logs, \
             patch("advanced_rag.k8s.client.list_events") as mock_events:
            mock_logs.return_value = "Allocating memory...\nKilled"
            mock_events.return_value = []

            detail = inspect_pod_deep(mock_pod, "fault-lab")

            self.assertIn("OOMKilled", detail.termination_reasons)
            self.assertIn(137, detail.exit_codes)
            self.assertEqual(detail.resource_limits["mem-hog"]["memory"], "128Mi")

    # --------------------------------------------------------------------------
    # 3. Telemetry Citations & Diagnostic Chunk Prioritization
    # --------------------------------------------------------------------------

    def test_build_diagnostic_chunks_contains_all_evidence(self):
        """Test formatting of live pod status, logs, events, and incident into prioritized citations."""
        info = OperationalQueryInfo(
            is_operational=True,
            resource_name="crashloop-demo",
            namespace="fault-lab",
        )
        diag = LiveDiagnosticsResult(
            query_info=info,
            cluster_name="kind-rag-advanced",
            cluster_version="v1.32.2",
            k8s_available=True,
        )

        diag.target_resources.append(
            LiveResourceDetail(
                resource_type="pod",
                name="crashloop-demo",
                namespace="fault-lab",
                phase="Running",
                ready=False,
                restart_count=33,
                termination_reasons=["CrashLoopBackOff", "Error"],
                exit_codes=[1],
                current_logs="Application starting...\nApplication crashed",
                previous_logs="Application starting...\nApplication crashed",
                events=[{"type": "Warning", "reason": "BackOff", "message": "Back-off restart", "count": 610}],
            )
        )
        diag.incidents.append(
            {
                "id": 46,
                "title": "CrashLoopBackOff in fault-lab/crashloop-demo",
                "severity": "sev2",
                "resolution_status": "open",
                "root_cause_category": "bad_deploy",
                "description": "Pod crashloop-demo entering backoff",
                "affected_resources": '["fault-lab/crashloop-demo"]',
                "troubleshooting_actions": "Inspect pod logs with kubectl logs --previous",
            }
        )

        chunks = build_diagnostic_chunks(diag)

        self.assertGreaterEqual(len(chunks), 4)
        sources = [c.chunk.source for c in chunks]

        # Ensure exact URIs are generated for inline citations
        self.assertIn("k8s://cluster/fault-lab/pods/crashloop-demo", sources)
        self.assertIn("k8s://logs/fault-lab/crashloop-demo", sources)
        self.assertIn("k8s://events/fault-lab/crashloop-demo", sources)
        self.assertIn("postgresql://sre_copilot/incidents", sources)

        # Ensure diagnostic chunks receive top priority scores (>= 0.95)
        for c in chunks:
            self.assertGreaterEqual(c.score, 0.95)
            self.assertTrue(c.rerank_is_authoritative)

    # --------------------------------------------------------------------------
    # 4. Resilience & Graceful Offline Degradation
    # --------------------------------------------------------------------------

    def test_k8s_api_unavailable_generates_warning_chunk(self):
        """When Kubernetes API is unreachable, generate an explicit warning chunk and never fabricate."""
        info = OperationalQueryInfo(is_operational=True, resource_name="crashloop-demo")
        diag = LiveDiagnosticsResult(
            query_info=info,
            k8s_available=False,
            error_message="HTTPSConnectionPool: Connection refused to 127.0.0.1:6443",
        )

        chunks = build_diagnostic_chunks(diag)
        self.assertEqual(len(chunks), 1)
        c = chunks[0]
        self.assertEqual(c.chunk.doc_type, "k8s_error")
        self.assertIn("LIVE KUBERNETES API ERROR", c.chunk.text)
        self.assertIn("Connection refused", c.chunk.text)

    # --------------------------------------------------------------------------
    # 5. Prompt Enforcement: 9-Part SRE Root Cause Analysis
    # --------------------------------------------------------------------------

    def test_sre_rca_prompt_enforces_all_nine_headings(self):
        """Ensure system prompt requires all 9 structured RCA sections for operational queries."""
        from advanced_rag.llm import prompts

        expected_sections = [
            "### Incident Summary",
            "### Current Status",
            "### What Is Happening?",
            "### Root Cause",
            "### Expected vs Actual Behaviour",
            "### Impact Analysis",
            "### Recommended Resolution",
            "### Verification",
            "### Related Knowledge",
        ]

        for section in expected_sections:
            self.assertIn(
                section,
                prompts.ANSWER_SYSTEM,
                f"Missing required RCA heading in system prompt: {section}",
            )

    # --------------------------------------------------------------------------
    # 6. Core Intelligence & Accurate Resource Routing Verification
    # --------------------------------------------------------------------------

    def test_intelligent_query_classification_eight_categories(self):
        """Verify intelligent classification into all 8 distinct operational & knowledge categories."""
        test_cases = [
            ("Why is crashloop-demo pod failing in fault-lab?", QueryCategory.LIVE_K8S_TROUBLESHOOT),
            ("Why did oomkill-demo pod terminate with exit code 137?", QueryCategory.LIVE_K8S_TROUBLESHOOT),
            ("What pods are in CrashLoopBackOff across the cluster?", QueryCategory.CLUSTER_SCAN),
            ("Show the previous logs of all failed containers", QueryCategory.CLUSTER_SCAN),
            ("Recurring errors across namespaces", QueryCategory.CLUSTER_SCAN),
            ("What was the root cause and troubleshooting action for incident #46?", QueryCategory.HISTORICAL_INCIDENTS),
            ("Show all active SEV1 and SEV2 incidents recorded for fault-lab", QueryCategory.HISTORICAL_INCIDENTS),
            ("How many sev1 incidents occurred?", QueryCategory.POSTGRES_SQL),
            ("How many failed deployments in database?", QueryCategory.POSTGRES_SQL),
            ("How do I configure memory limits in kubernetes?", QueryCategory.QDRANT_RUNBOOK),
            ("Pod lifecycle phases documentation", QueryCategory.QDRANT_RUNBOOK),
            ("What is the cache status and hit rate?", QueryCategory.CACHE_STATUS),
            ("Show memory cache statistics", QueryCategory.CACHE_STATUS),
            ("What is a Kubernetes DaemonSet?", QueryCategory.GENERAL_KNOWLEDGE),
            ("What are the latest kubernetes 1.32 release notes?", QueryCategory.EXTERNAL_DOCS),
        ]

        for query, expected_cat in test_cases:
            with self.subTest(query=query, expected=expected_cat):
                cls = classify_query(query)
                self.assertEqual(cls.category, expected_cat, f"Query '{query}' classified as {cls.category}, expected {expected_cat}")

    def test_accurate_resource_identification_no_substitution(self):
        """Verify accurate identification: cluster scans must never substitute an unrelated single pod."""
        scan_q = "Show the previous logs of all failed containers"
        cls = classify_query(scan_q)
        self.assertEqual(cls.category, QueryCategory.CLUSTER_SCAN)
        self.assertTrue(cls.scan_all_degraded)
        self.assertIsNone(cls.resource_name, "Cluster scan must not assign an arbitrary single pod name")

    def test_healthy_pod_reported_as_healthy(self):
        """Verify that healthy workloads (Running, Ready=True, 0 restarts) are confirmed healthy."""
        healthy_pod = {
            "metadata": {"name": "postgres-0", "namespace": "database"},
            "spec": {"nodeName": "worker-1", "containers": [{"name": "db", "image": "postgres:16"}]},
            "status": {
                "phase": "Running",
                "conditions": [{"type": "Ready", "status": "True"}],
                "containerStatuses": [{"name": "db", "restartCount": 0, "state": {"running": {}}}],
            },
        }
        detail = inspect_pod_deep(healthy_pod, "database")
        diag = LiveDiagnosticsResult(
            query_info=OperationalQueryInfo(is_operational=True, resource_name="postgres-0", namespace="database"),
            target_resources=[detail],
        )
        chunks = build_diagnostic_chunks(diag)
        self.assertTrue(len(chunks) >= 1)
        self.assertIn("HEALTHY & OPERATIONAL", chunks[0].chunk.text)
        self.assertIn("Phase: Running | Ready: True | Restarts: 0", chunks[0].chunk.text)

    def test_cache_status_routing_and_direct_metrics(self):
        """Verify that cache status queries route directly to cache inspection without LLM or DB calls."""
        state = {
            "question": "What is the cache status and hit rate?",
            "original_question": "What is the cache status and hit rate?",
            "trace": [],
        }
        res = route_node(state)
        self.assertTrue(res.get("cached"))
        self.assertEqual(res.get("cache_kind"), "cache_status_inspection")
        self.assertIn("Application Cache Status & Performance Statistics", res.get("answer", ""))
        self.assertIn("Hit Rate", res.get("answer", ""))

    def test_diagnostic_fallback_answer_on_rate_limit(self):
        """Verify that when LLM encounters a rate limit (413/429), an evidence-based report is generated."""
        c = Chunk(
            id="k8s-live-test",
            text="Resource: POD fault-lab/crashloop-demo\nPhase: Running\nRestarts: 33\nExitCode: 1",
            source="k8s://cluster/fault-lab/pods/crashloop-demo",
            title="Live Kubernetes Pod Inspection",
            section="fault-lab/crashloop-demo",
            doc_type="k8s_live",
        )
        rc = RetrievedChunk(chunk=c, retrieval_score=1.0, rerank_score=1.0, rerank_is_authoritative=True)
        fallback = build_diagnostic_fallback_answer(
            state={"question": "Why is crashloop-demo failing?", "original_question": "Why is crashloop-demo failing?"},
            chunks=[rc],
            error_type="APIStatusError",
        )
        self.assertIn("Incident Summary & Diagnostic Findings", fallback)
        self.assertIn("crashloop-demo", fallback)
        self.assertIn("ExitCode: 1", fallback)
        self.assertIn("kubectl get pods", fallback)

    def test_node_pressure_and_readiness_diagnostics_chunks(self):
        """Verify extraction and chunking of node conditions, MemoryPressure, and DiskPressure."""
        diag = LiveDiagnosticsResult(
            query_info=OperationalQueryInfo(is_operational=True, resource_type="node"),
            target_nodes=[
                {
                    "name": "worker-1",
                    "ready": True,
                    "memory_pressure": True,
                    "disk_pressure": False,
                    "pid_pressure": False,
                    "kubelet_version": "v1.32.0",
                    "allocatable": {"cpu": "4", "memory": "16Gi", "pods": "110"},
                }
            ],
        )
        chunks = build_diagnostic_chunks(diag)
        node_chunks = [c for c in chunks if c.chunk.doc_type == "k8s_node"]
        self.assertEqual(len(node_chunks), 1)
        self.assertIn("MemoryPressure", node_chunks[0].chunk.text)
        self.assertIn("worker-1", node_chunks[0].chunk.text)
        self.assertIn("READY", node_chunks[0].chunk.text)

    def test_deployment_availability_diagnostics_chunks(self):
        """Verify extraction and chunking of deployment replicas and progressing conditions."""
        diag = LiveDiagnosticsResult(
            query_info=OperationalQueryInfo(is_operational=True, resource_type="deployment"),
            target_deployments=[
                {
                    "name": "backend",
                    "namespace": "default",
                    "replicas": 3,
                    "available_replicas": 1,
                    "ready_replicas": 1,
                    "updated_replicas": 3,
                    "conditions": {"Available": "False", "Progressing": "True"},
                }
            ],
        )
        chunks = build_diagnostic_chunks(diag)
        dep_chunks = [c for c in chunks if c.chunk.doc_type == "k8s_deployment"]
        self.assertEqual(len(dep_chunks), 1)
        self.assertIn("backend", dep_chunks[0].chunk.text)
        self.assertIn("Desired=3, Available=1", dep_chunks[0].chunk.text)

    def test_multi_pod_failed_container_logs_chunk(self):
        """Verify multi-pod previous container log extraction for cluster scans."""
        diag = LiveDiagnosticsResult(
            query_info=OperationalQueryInfo(is_operational=True, scan_all_degraded=True),
            failed_container_logs={
                "fault-lab/crashloop-demo": "FATAL: connection refused\nexit status 1",
                "fault-lab/oomkill-demo": "panic: runtime out of memory\nexit status 137",
            },
        )
        chunks = build_diagnostic_chunks(diag)
        log_chunks = [c for c in chunks if c.chunk.id == "k8s-failed-container-logs"]
        self.assertEqual(len(log_chunks), 1)
        self.assertIn("crashloop-demo", log_chunks[0].chunk.text)
        self.assertIn("oomkill-demo", log_chunks[0].chunk.text)
        self.assertIn("exit status 137", log_chunks[0].chunk.text)

    def test_historical_incident_retrieval_and_resolutions(self):
        """Verify historical incident lookups extract structured resolutions from PostgreSQL records."""
        diag = LiveDiagnosticsResult(
            query_info=OperationalQueryInfo(is_operational=True, resource_name="46"),
            incidents=[
                {
                    "id": 46,
                    "title": "CrashLoopBackOff in fault-lab",
                    "severity": "sev1",
                    "resolution_status": "resolved",
                    "root_cause_category": "configuration",
                    "description": "Container command failed with exit code 1",
                    "affected_resources": "fault-lab/crashloop-demo",
                    "troubleshooting_actions": "Correct entrypoint command and rebuild manifest",
                }
            ],
        )
        chunks = build_diagnostic_chunks(diag)
        inc_chunks = [c for c in chunks if c.chunk.doc_type == "postgres_incidents"]
        self.assertEqual(len(inc_chunks), 1)
        self.assertIn("Incident #46", inc_chunks[0].chunk.text)
        self.assertIn("SEV1", inc_chunks[0].chunk.text)
        self.assertIn("recommended troubleshooting", inc_chunks[0].chunk.text.lower())
        self.assertIn("correct entrypoint command and rebuild manifest", inc_chunks[0].chunk.text.lower())

    def test_qdrant_runbook_retrieval_flow(self):
        """Verify documentation/runbook questions are routed to Qdrant and do not query live K8s."""
        cls = classify_query("How do I configure memory limits in kubernetes?")
        self.assertEqual(cls.category, QueryCategory.QDRANT_RUNBOOK)
        self.assertTrue(cls.requires_qdrant)
        self.assertFalse(cls.requires_live_k8s)
        self.assertFalse(cls.is_operational)

    def test_text2sql_query_classification_and_routing(self):
        """Verify analytical aggregate queries are classified as POSTGRES_SQL and routed to SQL."""
        cls = classify_query("How many sev1 incidents occurred?")
        self.assertEqual(cls.category, QueryCategory.POSTGRES_SQL)
        self.assertTrue(cls.requires_sql)

        state = {
            "question": "How many sev1 incidents occurred?",
            "original_question": "How many sev1 incidents occurred?",
            "trace": [],
        }
        res = route_node(state)
        self.assertEqual(res.get("route"), Route.SQL)
        self.assertEqual(res.get("query_intent"), "postgres_sql")

    # =========================================================================
    # No LLM Mode Tests (Requirements 1 - 10)
    # =========================================================================

    def test_no_llm_kubernetes_troubleshooting_evidence(self):
        """Requirement 2, 4, 5, 8: Test live Kubernetes troubleshooting in No LLM mode."""
        c_pod = Chunk(
            id="k8s-live-oomkill",
            text="LIVE POD STATUS: fault-lab/oomkill-demo\nPhase: Running | Ready: False | Restarts: 12\nExitCodes: [137]\nReasons: ['OOMKilled']\nNode: worker-1 | IP: 10.244.1.15\nLimits: CPU=100m, Memory=50Mi",
            source="k8s://cluster/fault-lab/pods/oomkill-demo",
            title="Live Kubernetes Pod Inspection",
            section="fault-lab/oomkill-demo",
            doc_type="k8s_live",
        )
        c_logs = Chunk(
            id="k8s-logs-oomkill",
            text="fatal error: runtime: out of memory\nruntime stack:\n[signal SIGSEGV: segmentation violation]",
            source="k8s://cluster/fault-lab/pods/oomkill-demo/logs",
            title="Live Container Logs",
            section="oomkill-demo logs",
            doc_type="k8s_logs",
        )
        rc_pod = RetrievedChunk(chunk=c_pod, retrieval_score=1.0, rerank_score=1.0, rerank_is_authoritative=True)
        rc_logs = RetrievedChunk(chunk=c_logs, retrieval_score=0.98, rerank_score=0.98, rerank_is_authoritative=True)

        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [rc_pod, rc_logs],
            question="Why did oomkill-demo terminate with exit code 137?",
            query_intent="live_k8s_troubleshoot",
            target_resource="oomkill-demo",
            target_namespace="fault-lab",
        )

        # Headings, structured sections, evidence
        self.assertIn("Operational Telemetry & SRE Evidence Report", ans)
        self.assertIn("Live Kubernetes Workload Status", ans)
        self.assertIn("Container Crash Logs", ans)
        self.assertIn("ExitCodes: [137]", ans)
        self.assertIn("OOMKilled", ans)
        self.assertIn("Limits: CPU=100m, Memory=50Mi", ans)
        self.assertIn("k8s://cluster/fault-lab/pods/oomkill-demo", ans)
        self.assertIn("Confirmed Operational Findings", ans)
        self.assertIn("Unavailable Information", ans)
        self.assertIn("No language model was called", ans)

    def test_no_llm_cluster_wide_scan_report(self):
        """Requirement 2, 5: Test cluster scan in No LLM mode."""
        c_scan = Chunk(
            id="k8s-cluster-degraded-scan",
            text="LIVE CLUSTER SCAN: DEGRADED WORKLOADS (3 pods degraded):\n- fault-lab/crashloop-demo: Phase=Running, Restarts=33 Reasons: CrashLoopBackOff ExitCodes: [1]\n- fault-lab/oomkill-demo: Phase=Running, Restarts=12 Reasons: OOMKilled ExitCodes: [137]\n- fault-lab/imagepull-demo: Phase=Pending, Restarts=0 Reasons: ImagePullBackOff",
            source="k8s://cluster/workloads/degraded",
            title="Live Cluster Degraded Workloads Scan",
            section="Cluster Workload Health",
            doc_type="k8s_scan",
        )
        rc_scan = RetrievedChunk(chunk=c_scan, retrieval_score=0.97, rerank_score=0.97, rerank_is_authoritative=True)

        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [rc_scan],
            question="What pods are in CrashLoopBackOff across the cluster?",
            query_intent="cluster_scan",
        )

        self.assertIn("Cluster-Wide Degradation Audit", ans)
        self.assertIn("crashloop-demo", ans)
        self.assertIn("oomkill-demo", ans)
        self.assertIn("imagepull-demo", ans)
        self.assertIn("k8s://cluster/workloads/degraded", ans)
        self.assertIn("Confirmed Operational Findings", ans)

    def test_no_llm_postgresql_historical_incident_queries(self):
        """Requirement 3, 4: Test PostgreSQL incident records presentation in No LLM mode."""
        c_inc = Chunk(
            id="pg-incidents-1",
            text="Incident #46: [SEV2] CrashLoopBackOff in fault-lab/crashloop-demo\n  Status: open | Category: configuration\n  Description: Pod repeatedly restarts due to entrypoint failure\n  Affected Resources: fault-lab/crashloop-demo\n  Recommended Troubleshooting: Check previous logs and verify startup script",
            source="postgresql://sre_copilot/incidents",
            title="PostgreSQL SRE Incident Database",
            section="Historical & Open Incidents",
            doc_type="postgres_incidents",
        )
        rc_inc = RetrievedChunk(chunk=c_inc, retrieval_score=0.96, rerank_score=0.96, rerank_is_authoritative=True)

        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [rc_inc],
            question="What was the root cause and troubleshooting action for incident #46?",
            query_intent="historical_incidents",
            target_resource="46",
        )

        self.assertIn("Structured Incident Records (PostgreSQL Database)", ans)
        self.assertIn("Incident #46", ans)
        self.assertIn("SEV2", ans)
        self.assertIn("Recommended Troubleshooting", ans)
        self.assertIn("postgresql://sre_copilot/incidents", ans)

    def test_no_llm_qdrant_runbook_retrieval_and_filtering(self):
        """Requirement 1, 3: Test relevant runbook retrieval and filtering in No LLM mode."""
        c_rel = Chunk(
            id="qdrant-runbook-1",
            text="To configure memory limits, specify resources.limits.memory in the Pod specification. Example:\nresources:\n  limits:\n    memory: '128Mi'",
            source="kubernetes/cluster-administration/reserve-compute-resources.md",
            title="Reserve Compute Resources",
            section="Configuring Memory Limits",
            doc_type="runbook",
        )
        c_unrel = Chunk(
            id="qdrant-runbook-unrelated",
            text="Helm hooks allow the chart developer to perform actions at certain points in a release lifecycle.",
            source="helm/advanced/chart-hooks.md",
            title="Chart Lifecycle Hooks",
            section="Hooks",
            doc_type="runbook",
        )
        rc_rel = RetrievedChunk(chunk=c_rel, retrieval_score=0.88, rerank_score=0.88, rerank_is_authoritative=True)
        rc_unrel = RetrievedChunk(chunk=c_unrel, retrieval_score=0.05, rerank_score=0.05, rerank_is_authoritative=False)

        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [rc_rel, rc_unrel],
            question="How do I configure memory limits in kubernetes?",
            query_intent="qdrant_runbook",
        )

        self.assertIn("Documented Operational Runbooks", ans)
        self.assertIn("Reserve Compute Resources", ans)
        self.assertIn("resources.limits.memory", ans)
        # Unrelated Helm hook chunk MUST be filtered out (Requirement 1)
        self.assertNotIn("Chart Lifecycle Hooks", ans)

    def test_no_llm_document_metadata_retrieval(self):
        """Requirement 3, 4: Test document metadata retrieval in No LLM mode."""
        c_meta = Chunk(
            id="doc-meta-1",
            text="DOCUMENT REGISTRY & METADATA:\n- Document ID: `builtin_kubernetes_reserve_compute_resources` | Title: 'Reserve Compute Resources' | Type: md | Status: indexed | Source: kubernetes/cluster-administration/reserve-compute-resources.md",
            source="data/uploads/registry.json",
            title="Knowledge Base Document Registry",
            section="Document Metadata Records",
            doc_type="document_metadata",
        )
        rc_meta = RetrievedChunk(chunk=c_meta, retrieval_score=1.0, rerank_score=1.0, rerank_is_authoritative=True)

        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [rc_meta],
            question="Show document metadata for reserve-compute-resources",
            query_intent="document_metadata",
            target_resource="reserve-compute-resources",
        )

        self.assertIn("Knowledge Base Document Registry & Metadata", ans)
        self.assertIn("reserve_compute_resources", ans)
        self.assertIn("data/uploads/registry.json", ans)

    def test_no_llm_fallback_when_no_data_found(self):
        """Requirement 9: Test that missing data explains what is missing rather than showing unrelated passages."""
        from advanced_rag.llm.extractive import extractive_answer
        ans = extractive_answer(
            [],
            question="Show details for nonexistent-workload-xyz in unknown-namespace",
            target_resource="nonexistent-workload-xyz",
            target_namespace="unknown-namespace",
        )

        self.assertIn("No Relevant Information Found", ans)
        self.assertIn("Missing Information & Evidence Breakdown", ans)
        self.assertIn("nonexistent-workload-xyz", ans)
        self.assertIn("unknown-namespace", ans)
        self.assertIn("Recommended Action", ans)

    def test_no_llm_guarantee_no_language_model_called(self):
        """Requirement 8: Strictly guarantee that language models are NEVER called in No LLM mode."""
        from unittest.mock import MagicMock, patch
        from advanced_rag.graph.nodes import generate_node

        mock_llm = MagicMock()
        mock_llm.complete.side_effect = AssertionError("LLM complete() MUST NOT be called in No LLM mode!")
        mock_llm.complete_json.side_effect = AssertionError("LLM complete_json() MUST NOT be called in No LLM mode!")

        state = {
            "question": "Why is crashloop-demo pod failing in fault-lab namespace?",
            "original_question": "Why is crashloop-demo pod failing in fault-lab namespace?",
            "force_extractive": True,
            "chunks": [
                RetrievedChunk(
                    chunk=Chunk(
                        id="k8s-test",
                        text="Pod fault-lab/crashloop-demo ExitCode: 1",
                        source="k8s://cluster/fault-lab/crashloop-demo",
                        doc_type="k8s_live",
                    ),
                    retrieval_score=1.0,
                )
            ],
            "context_chunks": [],
            "trace": [],
        }

        with patch("advanced_rag.graph.nodes.get_llm", return_value=mock_llm):
            result = generate_node(state)
            self.assertTrue(result.get("extractive"))
            self.assertIn("fault-lab/crashloop-demo", result.get("answer"))
            mock_llm.complete.assert_not_called()
            mock_llm.complete_json.assert_not_called()


if __name__ == "__main__":
    unittest.main()
