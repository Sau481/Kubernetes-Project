/**
 * Kubernetes SRE Query - Demo Mode Fixtures
 * All fixtures adhere strictly to the verified backend API schemas.
 */
(function (global) {
  "use strict";

  var DEMO_HEALTH = {
    status: "ok",
    indexed_chunks: 486,
    llm_mode: "live",
    model: "claude-3-5-sonnet",
    vector_store: "qdrant (embedded: ./data/qdrant)",
    sql_dialect: "postgresql",
    checkpoint_backend: "memory",
    cache: "in-process",
    features: {
      hyde: true,
      crag: true,
      self_rag: true,
      text2sql: true,
      guardrails: true,
      cache: true
    }
  };

  var DEMO_K8S_SUMMARY = {
    total_pods: 24,
    total_deployments: 8,
    total_events: 19,
    pods: [
      { name: "payment-processor-79d8c89b-x92zk", namespace: "prod", phase: "Running" },
      { name: "payment-processor-79d8c89b-pq4nm", namespace: "prod", phase: "Running" },
      { name: "checkout-api-5c9dfbb49-2lm4k", namespace: "prod", phase: "Running" },
      { name: "checkout-api-5c9dfbb49-9k12x", namespace: "prod", phase: "Running" },
      { name: "orders-worker-6789df-8zpw1", namespace: "prod", phase: "Pending" },
      { name: "auth-service-589fc7b56-k29pl", namespace: "prod", phase: "Running" },
      { name: "inventory-db-0", namespace: "data", phase: "Running" },
      { name: "redis-cluster-0", namespace: "data", phase: "Running" },
      { name: "postgres-backup-cron-2849-xk39z", namespace: "data", phase: "Failed" },
      { name: "ingress-nginx-controller-849cf8b98-j8z4d", namespace: "ingress-nginx", phase: "Running" },
      { name: "ingress-nginx-controller-849cf8b98-m4x1q", namespace: "ingress-nginx", phase: "Running" },
      { name: "prometheus-k8s-0", namespace: "monitoring", phase: "Running" },
      { name: "grafana-core-7d98b9-w8z2k", namespace: "monitoring", phase: "Running" }
    ],
    deployments: [
      { name: "payment-processor", namespace: "prod", replicas: 3, ready_replicas: 1 },
      { name: "checkout-api", namespace: "prod", replicas: 2, ready_replicas: 2 },
      { name: "orders-worker", namespace: "prod", replicas: 2, ready_replicas: 0 },
      { name: "auth-service", namespace: "prod", replicas: 3, ready_replicas: 3 },
      { name: "ingress-nginx-controller", namespace: "ingress-nginx", replicas: 2, ready_replicas: 2 },
      { name: "grafana-core", namespace: "monitoring", replicas: 1, ready_replicas: 1 }
    ],
    recent_events: [
      {
        type: "Warning",
        reason: "BackOff",
        message: "Back-off restarting failed container payment-worker in pod payment-processor-79d8c89b-x92zk_prod",
        namespace: "prod",
        timestamp: new Date(Date.now() - 3 * 60 * 1000).toISOString()
      },
      {
        type: "Warning",
        reason: "OOMKilled",
        message: "Memory limit cgroup exceeded: container payment-worker consumed 514Mi of limit 512Mi",
        namespace: "prod",
        timestamp: new Date(Date.now() - 6 * 60 * 1000).toISOString()
      },
      {
        type: "Warning",
        reason: "FailedCreate",
        message: "Error creating pod orders-worker-6789df-8zpw1: ImagePullBackOff (repo rate limit exceeded)",
        namespace: "prod",
        timestamp: new Date(Date.now() - 15 * 60 * 1000).toISOString()
      },
      {
        type: "Normal",
        reason: "ScalingReplicaSet",
        message: "Scaled up replica set checkout-api-5c9dfbb49 to 2",
        namespace: "prod",
        timestamp: new Date(Date.now() - 45 * 60 * 1000).toISOString()
      },
      {
        type: "Normal",
        reason: "LeaderElection",
        message: "ingress-nginx-controller-849cf8b98-j8z4d became leader",
        namespace: "ingress-nginx",
        timestamp: new Date(Date.now() - 120 * 60 * 1000).toISOString()
      }
    ]
  };

  var DEMO_RAW_PODS = [
    {
      metadata: {
        name: "payment-processor-79d8c89b-x92zk",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 14 * 3600 * 1000).toISOString(),
        labels: { app: "payment-processor", tier: "backend", env: "production" }
      },
      spec: {
        nodeName: "k8s-node-worker-01",
        containers: [{ name: "payment-worker", image: "registry.internal/sre/payment-processor:v2.4.1" }]
      },
      status: {
        phase: "Running",
        containerStatuses: [
          {
            name: "payment-worker",
            ready: false,
            restartCount: 14,
            state: {
              waiting: {
                reason: "CrashLoopBackOff",
                message: "back-off 5m0s restarting failed container=payment-worker pod=payment-processor-79d8c89b-x92zk"
              }
            },
            lastState: {
              terminated: {
                exitCode: 137,
                reason: "OOMKilled",
                startedAt: new Date(Date.now() - 6 * 60 * 1000).toISOString(),
                finishedAt: new Date(Date.now() - 5 * 60 * 1000).toISOString()
              }
            }
          }
        ]
      }
    },
    {
      metadata: {
        name: "payment-processor-79d8c89b-pq4nm",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 14 * 3600 * 1000).toISOString(),
        labels: { app: "payment-processor", tier: "backend" }
      },
      spec: {
        nodeName: "k8s-node-worker-02",
        containers: [{ name: "payment-worker", image: "registry.internal/sre/payment-processor:v2.4.1" }]
      },
      status: {
        phase: "Running",
        containerStatuses: [
          {
            name: "payment-worker",
            ready: true,
            restartCount: 2,
            state: { running: { startedAt: new Date(Date.now() - 2 * 3600 * 1000).toISOString() } },
            lastState: {
              terminated: {
                exitCode: 137,
                reason: "OOMKilled",
                finishedAt: new Date(Date.now() - 2 * 3600 * 1000).toISOString()
              }
            }
          }
        ]
      }
    },
    {
      metadata: {
        name: "checkout-api-5c9dfbb49-2lm4k",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 48 * 3600 * 1000).toISOString(),
        labels: { app: "checkout-api", tier: "frontend" }
      },
      spec: {
        nodeName: "k8s-node-worker-01",
        containers: [{ name: "checkout", image: "registry.internal/sre/checkout:v1.9.0" }]
      },
      status: {
        phase: "Running",
        containerStatuses: [
          {
            name: "checkout",
            ready: true,
            restartCount: 0,
            state: { running: { startedAt: new Date(Date.now() - 48 * 3600 * 1000).toISOString() } }
          }
        ]
      }
    },
    {
      metadata: {
        name: "orders-worker-6789df-8zpw1",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 20 * 60 * 1000).toISOString(),
        labels: { app: "orders-worker", tier: "backend" }
      },
      spec: {
        nodeName: "k8s-node-worker-03",
        containers: [{ name: "worker", image: "registry.internal/sre/orders-worker:v3.0.0-rc1" }]
      },
      status: {
        phase: "Pending",
        containerStatuses: [
          {
            name: "worker",
            ready: false,
            restartCount: 0,
            state: {
              waiting: {
                reason: "ImagePullBackOff",
                message: "Failed to pull image registry.internal/sre/orders-worker:v3.0.0-rc1: rpc error: code = Unknown desc = error response from daemon: toomanyrequests"
              }
            }
          }
        ]
      }
    },
    {
      metadata: {
        name: "postgres-backup-cron-2849-xk39z",
        namespace: "data",
        creationTimestamp: new Date(Date.now() - 5 * 3600 * 1000).toISOString(),
        labels: { app: "db-backup", component: "database" }
      },
      spec: {
        nodeName: "k8s-node-worker-02",
        containers: [{ name: "backup", image: "postgres:15-alpine" }]
      },
      status: {
        phase: "Failed",
        containerStatuses: [
          {
            name: "backup",
            ready: false,
            restartCount: 0,
            state: {
              terminated: {
                exitCode: 1,
                reason: "Error",
                message: "pg_dump: error: connection to server on socket failed: Connection refused"
              }
            }
          }
        ]
      }
    },
    {
      metadata: {
        name: "ingress-nginx-controller-849cf8b98-j8z4d",
        namespace: "ingress-nginx",
        creationTimestamp: new Date(Date.now() - 72 * 3600 * 1000).toISOString(),
        labels: { "app.kubernetes.io/name": "ingress-nginx" }
      },
      spec: {
        nodeName: "k8s-node-worker-01",
        containers: [{ name: "controller", image: "registry.k8s.io/ingress-nginx/controller:v1.8.1" }]
      },
      status: {
        phase: "Running",
        containerStatuses: [
          {
            name: "controller",
            ready: true,
            restartCount: 0,
            state: { running: { startedAt: new Date(Date.now() - 72 * 3600 * 1000).toISOString() } }
          }
        ]
      }
    },
    {
      metadata: {
        name: "prometheus-k8s-0",
        namespace: "monitoring",
        creationTimestamp: new Date(Date.now() - 96 * 3600 * 1000).toISOString(),
        labels: { app: "prometheus" }
      },
      spec: {
        nodeName: "k8s-node-worker-03",
        containers: [{ name: "prometheus", image: "quay.io/prometheus/prometheus:v2.45.0" }]
      },
      status: {
        phase: "Running",
        containerStatuses: [
          {
            name: "prometheus",
            ready: true,
            restartCount: 0,
            state: { running: { startedAt: new Date(Date.now() - 96 * 3600 * 1000).toISOString() } }
          }
        ]
      }
    }
  ];

  var DEMO_RAW_DEPLOYMENTS = [
    {
      metadata: {
        name: "payment-processor",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 14 * 24 * 3600 * 1000).toISOString()
      },
      spec: { replicas: 3 },
      status: {
        replicas: 3,
        readyReplicas: 1,
        availableReplicas: 1,
        updatedReplicas: 3,
        conditions: [
          { type: "Available", status: "False", reason: "MinimumReplicasUnavailable", message: "Deployment has minimum availability." },
          { type: "Progressing", status: "True", reason: "ReplicaSetUpdated", message: "ReplicaSet payment-processor-79d8c89b has successfully progressed." }
        ]
      }
    },
    {
      metadata: {
        name: "checkout-api",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 30 * 24 * 3600 * 1000).toISOString()
      },
      spec: { replicas: 2 },
      status: {
        replicas: 2,
        readyReplicas: 2,
        availableReplicas: 2,
        updatedReplicas: 2,
        conditions: [
          { type: "Available", status: "True", reason: "MinimumReplicasAvailable", message: "Deployment has minimum availability." },
          { type: "Progressing", status: "True", reason: "NewReplicaSetAvailable", message: "ReplicaSet checkout-api-5c9dfbb49 is available." }
        ]
      }
    },
    {
      metadata: {
        name: "orders-worker",
        namespace: "prod",
        creationTimestamp: new Date(Date.now() - 5 * 24 * 3600 * 1000).toISOString()
      },
      spec: { replicas: 2 },
      status: {
        replicas: 2,
        readyReplicas: 0,
        availableReplicas: 0,
        updatedReplicas: 2,
        conditions: [
          { type: "Available", status: "False", reason: "MinimumReplicasUnavailable", message: "Deployment has minimum availability." },
          { type: "Progressing", status: "False", reason: "ProgressDeadlineExceeded", message: "ReplicaSet orders-worker-6789df has timed out progressing." }
        ]
      }
    },
    {
      metadata: {
        name: "ingress-nginx-controller",
        namespace: "ingress-nginx",
        creationTimestamp: new Date(Date.now() - 60 * 24 * 3600 * 1000).toISOString()
      },
      spec: { replicas: 2 },
      status: {
        replicas: 2,
        readyReplicas: 2,
        availableReplicas: 2,
        updatedReplicas: 2,
        conditions: [
          { type: "Available", status: "True", reason: "MinimumReplicasAvailable", message: "Deployment has minimum availability." }
        ]
      }
    }
  ];

  var DEMO_RAW_EVENTS = [
    {
      type: "Warning",
      reason: "BackOff",
      message: "Back-off restarting failed container payment-worker in pod payment-processor-79d8c89b-x92zk_prod(4f1a23e9)",
      count: 24,
      lastTimestamp: new Date(Date.now() - 2 * 60 * 1000).toISOString(),
      metadata: { namespace: "prod" },
      involvedObject: { kind: "Pod", name: "payment-processor-79d8c89b-x92zk" }
    },
    {
      type: "Warning",
      reason: "OOMKilled",
      message: "Container payment-worker in pod payment-processor-79d8c89b-x92zk was terminated: exit code 137 (OOMKilled). Memory limit 512Mi reached.",
      count: 14,
      lastTimestamp: new Date(Date.now() - 5 * 60 * 1000).toISOString(),
      metadata: { namespace: "prod" },
      involvedObject: { kind: "Pod", name: "payment-processor-79d8c89b-x92zk" }
    },
    {
      type: "Warning",
      reason: "FailedCreate",
      message: "Error creating pod orders-worker-6789df-8zpw1: ImagePullBackOff (repo rate limit exceeded on upstream registry)",
      count: 7,
      lastTimestamp: new Date(Date.now() - 14 * 60 * 1000).toISOString(),
      metadata: { namespace: "prod" },
      involvedObject: { kind: "Pod", name: "orders-worker-6789df-8zpw1" }
    },
    {
      type: "Normal",
      reason: "Pulled",
      message: "Container image registry.internal/sre/checkout:v1.9.0 already present on machine",
      count: 1,
      lastTimestamp: new Date(Date.now() - 35 * 60 * 1000).toISOString(),
      metadata: { namespace: "prod" },
      involvedObject: { kind: "Pod", name: "checkout-api-5c9dfbb49-2lm4k" }
    },
    {
      type: "Normal",
      reason: "ScalingReplicaSet",
      message: "Scaled up replica set checkout-api-5c9dfbb49 to 2",
      count: 1,
      lastTimestamp: new Date(Date.now() - 45 * 60 * 1000).toISOString(),
      metadata: { namespace: "prod" },
      involvedObject: { kind: "Deployment", name: "checkout-api" }
    }
  ];

  var DEMO_LOGS_SAMPLE = [
    "2026-11-15T06:50:01.124Z [INFO] Initializing payment-processor v2.4.1 (node: k8s-node-worker-01)",
    "2026-11-15T06:50:02.049Z [INFO] Connected to PostgreSQL cluster (pool_size=20, timeout=5s)",
    "2026-11-15T06:50:02.812Z [INFO] Subscribed to Kafka topic 'prod.payments.incoming' (group: payment-workers)",
    "2026-11-15T06:52:14.331Z [INFO] Batch processing 4,800 settlement records...",
    "2026-11-15T06:54:19.491Z [WARN] JVM heap memory reached 468Mi of 512Mi limit (91.4% utilization)",
    "2026-11-15T06:54:21.002Z [WARN] Full GC triggered: took 1,482ms, reclaimed 18Mi",
    "2026-11-15T06:54:23.771Z [ERROR] java.lang.OutOfMemoryError: Java heap space",
    "2026-11-15T06:54:23.772Z [ERROR]    at com.internal.payment.SettlementBatch.expandBuffer(SettlementBatch.java:184)",
    "2026-11-15T06:54:23.773Z [ERROR]    at com.internal.payment.StreamProcessor.processNext(StreamProcessor.java:92)",
    "2026-11-15T06:54:23.901Z [CRIT] Kernel cgroup OOM invoked: Killed process 1408 (java) total-vm:1048576kB, anon-rss:524288kB, file-rss:0kB",
    "2026-11-15T06:54:24.015Z [ALERT] Container payment-worker terminated with SIGKILL (Exit Code 137)"
  ].join("\n");

  var DEMO_INCIDENTS = [
    {
      id: 104,
      cluster_id: 1,
      service: "payment-processor",
      severity: "sev1",
      title: "Payment Processor OOM CrashLoop in Production",
      description: "Payment processor pods repeatedly crash with exit code 137 due to memory leak under high batch settlement traffic.",
      root_cause_category: "resource_exhaustion",
      affected_resources: JSON.stringify(["pod/payment-processor-79d8c89b-x92zk", "deployment/payment-processor"]),
      troubleshooting_actions: "Increased container memory limit to 1Gi in staging, validating heap dump leak vector.",
      resolution_status: "investigating",
      started_at: new Date(Date.now() - 4 * 3600 * 1000).toISOString(),
      resolved_at: null,
      duration_minutes: 240,
      customer_impacting: 1,
      created_at: new Date(Date.now() - 4 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 10 * 60 * 1000).toISOString()
    },
    {
      id: 103,
      cluster_id: 1,
      service: "orders-worker",
      severity: "sev2",
      title: "Orders Worker ImagePullBackOff Deployment Block",
      description: "Deployment rolled out v3.0.0-rc1 image that is throttled by Docker Hub rate limits.",
      root_cause_category: "config_error",
      affected_resources: JSON.stringify(["deployment/orders-worker", "pod/orders-worker-6789df-8zpw1"]),
      troubleshooting_actions: "Configured imagePullSecrets to pull from internal Artifactory mirror.",
      resolution_status: "open",
      started_at: new Date(Date.now() - 1 * 3600 * 1000).toISOString(),
      resolved_at: null,
      duration_minutes: 60,
      customer_impacting: 0,
      created_at: new Date(Date.now() - 1 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 20 * 60 * 1000).toISOString()
    },
    {
      id: 102,
      cluster_id: 1,
      service: "ingress-nginx",
      severity: "sev1",
      title: "502 Bad Gateway Spikes During Canary Deploy",
      description: "Upstream target pod readiness probe failed before endpoints controller updated routing table.",
      root_cause_category: "network_ingress",
      affected_resources: JSON.stringify(["ingress/public-api", "service/checkout-api"]),
      troubleshooting_actions: "Added preStop sleep hook and increased initialDelaySeconds on liveness probe.",
      resolution_status: "resolved",
      started_at: new Date(Date.now() - 28 * 3600 * 1000).toISOString(),
      resolved_at: new Date(Date.now() - 26 * 3600 * 1000).toISOString(),
      duration_minutes: 120,
      customer_impacting: 1,
      created_at: new Date(Date.now() - 28 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 26 * 3600 * 1000).toISOString()
    },
    {
      id: 101,
      cluster_id: 1,
      service: "postgres-backup",
      severity: "sev3",
      title: "Nightly Database Backup CronJob Failure",
      description: "Cronjob attempted backup when maintenance lock was active on replica.",
      root_cause_category: "backup_failure",
      affected_resources: JSON.stringify(["cronjob/postgres-backup", "pod/postgres-backup-cron-2849-xk39z"]),
      troubleshooting_actions: "Rescheduled cron window to 04:00 UTC after replica maintenance completes.",
      resolution_status: "resolved",
      started_at: new Date(Date.now() - 72 * 3600 * 1000).toISOString(),
      resolved_at: new Date(Date.now() - 70 * 3600 * 1000).toISOString(),
      duration_minutes: 120,
      customer_impacting: 0,
      created_at: new Date(Date.now() - 72 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 70 * 3600 * 1000).toISOString()
    }
  ];

  var DEMO_HISTORY = [
    {
      id: 842,
      session_id: "demo-sess-01",
      thread_id: "thread-79ab4e12",
      question: "Why is my pod stuck in CrashLoopBackOff with exit code 137?",
      response: "The pod is terminating due to Linux Out-Of-Memory (OOM) killer signaling SIGKILL (128 + 9 = 137)...",
      response_status: "success",
      execution_time_ms: 1240.5,
      model_used: "claude-3-5-sonnet",
      related_incident_id: 104,
      user_feedback: "helpful",
      feedback_notes: "Accurately pointed out memory limits and heap sizing.",
      created_at: new Date(Date.now() - 2 * 3600 * 1000).toISOString(),
      incident_title: "Payment Processor OOM CrashLoop in Production",
      incident_severity: "sev1",
      incident_status: "investigating"
    },
    {
      id: 841,
      session_id: "demo-sess-01",
      thread_id: "thread-55cd89ff",
      question: "How many sev1 incidents did production clusters have since June 2026?",
      response: "Approved database query returned 3 records.",
      response_status: "success",
      execution_time_ms: 890.2,
      model_used: "text2sql",
      related_incident_id: null,
      user_feedback: null,
      feedback_notes: null,
      created_at: new Date(Date.now() - 5 * 3600 * 1000).toISOString()
    }
  ];

  var DEMO_APPROVAL_AUDIT = [
    {
      proposal_id: "prop-4a7b9c1d",
      thread_id: "thread-55cd89ff",
      sql_hash: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      sql_query: "SELECT id, service, title, started_at, duration_minutes FROM incidents WHERE severity = 'sev1' AND started_at >= '2026-06-01' ORDER BY started_at DESC LIMIT 50;",
      tables: ["incidents"],
      status: "completed",
      requested_at: new Date(Date.now() - 5 * 3600 * 1000).toISOString(),
      expires_at: new Date(Date.now() - 4 * 3600 * 1000).toISOString(),
      decided_at: new Date(Date.now() - (5 * 3600 - 30) * 1000).toISOString(),
      actor: "web_operator",
      rejection_reason: null,
      execution_started_at: new Date(Date.now() - (5 * 3600 - 32) * 1000).toISOString(),
      execution_completed_at: new Date(Date.now() - (5 * 3600 - 34) * 1000).toISOString(),
      execution_outcome: "2 rows returned in 21.4ms",
      dialect: "postgresql"
    },
    {
      proposal_id: "prop-9988aacc",
      thread_id: "thread-1234abcd",
      sql_hash: "a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e",
      sql_query: "SELECT service, count(*) as failed_deploys FROM incidents WHERE root_cause_category = 'config_error' GROUP BY service ORDER BY failed_deploys DESC;",
      tables: ["incidents"],
      status: "rejected",
      requested_at: new Date(Date.now() - 12 * 3600 * 1000).toISOString(),
      expires_at: new Date(Date.now() - 11 * 3600 * 1000).toISOString(),
      decided_at: new Date(Date.now() - (12 * 3600 - 45) * 1000).toISOString(),
      actor: "web_operator",
      rejection_reason: "Rejected by user: Query touches broad group without date constraint",
      execution_started_at: null,
      execution_completed_at: null,
      execution_outcome: null,
      dialect: "postgresql"
    }
  ];

  var DEMO_CACHE_STATS = {
    answer_cache: {
      backend: "in-process",
      hits: 142,
      misses: 29,
      evictions: 4,
      expired: 12,
      count: 48,
      max_entries: 500,
      hit_rate: 0.8304
    },
    embedding_cache: {
      backend: "in-process",
      hits: 890,
      misses: 112,
      evictions: 0,
      expired: 45,
      count: 230,
      max_entries: 2000,
      hit_rate: 0.8882
    },
    intent_cache: {
      backend: "in-process",
      hits: 312,
      misses: 45,
      evictions: 0,
      expired: 18,
      count: 75,
      max_entries: 500,
      hit_rate: 0.8739
    },
    retrieval_cache: {
      backend: "in-process",
      hits: 245,
      misses: 68,
      evictions: 2,
      expired: 15,
      count: 92,
      max_entries: 1000,
      hit_rate: 0.7827
    }
  };

  var DEMO_KNOWLEDGE_STATS = {
    inventory: {
      total_documents: 14,
      by_category: { kubernetes: 6, helm: 3, prometheus: 3, sre: 2 },
      by_component: { "core-k8s": 6, "package-manager": 3, "observability": 3, "incident-response": 2 },
      by_file_format: { md: 10, pdf: 2, txt: 2 },
      by_software_version: { "v1.28": 8, "v1.30": 6 },
      by_source_repository: { "k8s-sre-runbooks": 10, "community-docs": 4 },
      by_document_type: { runbook: 10, architecture: 2, policy: 2 }
    },
    indexing: {
      total_chunks: 486,
      embedded_dimension: 1536,
      average_chunk_size: 480
    },
    ingestion_status: {
      healthy: true,
      last_sync: new Date(Date.now() - 3600 * 1000).toISOString()
    },
    source_information: {
      active_collection: "k8s-runbooks-v1"
    }
  };

  var DEMO_KNOWLEDGE_DOCUMENTS = [
    {
      document_id: "builtin_k8s_oom_troubleshooting",
      source: "runbooks/kubernetes/pod-oom-troubleshooting.md",
      title: "Troubleshooting Pod Exit Code 137 and OOMKilled",
      file_type: "md",
      content_hash: "a4c28f1190bcda14",
      category: "kubernetes",
      component: "core-k8s",
      doc_type: "runbook",
      source_url: "https://git.internal/sre/runbooks/blob/main/k8s/pod-oom.md",
      source_repository: "k8s-sre-runbooks",
      source_version: "v1.28",
      source_commit: "9bf4c82",
      spdx_license: "Apache-2.0",
      attribution: "Internal SRE Team",
      document_status: "indexed",
      indexed_chunk_count: 38,
      collection_name: "k8s-runbooks-v1",
      created_at: new Date(Date.now() - 30 * 24 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 2 * 24 * 3600 * 1000).toISOString(),
      last_indexed_at: new Date(Date.now() - 2 * 24 * 3600 * 1000).toISOString(),
      last_error: null
    },
    {
      document_id: "builtin_ingress_502_playbook",
      source: "runbooks/kubernetes/ingress-502-bad-gateway.md",
      title: "Ingress-NGINX 502 Bad Gateway Investigation Runbook",
      file_type: "md",
      content_hash: "f7d18bc3210aa984",
      category: "kubernetes",
      component: "core-k8s",
      doc_type: "runbook",
      source_url: "https://git.internal/sre/runbooks/blob/main/k8s/ingress-502.md",
      source_repository: "k8s-sre-runbooks",
      source_version: "v1.28",
      source_commit: "41cb98e",
      spdx_license: "Apache-2.0",
      attribution: "Internal SRE Team",
      document_status: "indexed",
      indexed_chunk_count: 42,
      collection_name: "k8s-runbooks-v1",
      created_at: new Date(Date.now() - 25 * 24 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 1 * 24 * 3600 * 1000).toISOString(),
      last_indexed_at: new Date(Date.now() - 1 * 24 * 3600 * 1000).toISOString(),
      last_error: null
    },
    {
      document_id: "builtin_node_drain_procedure",
      source: "runbooks/sre/node-drain-change-control.md",
      title: "Node Draining & Cordoning Change Control Policy",
      file_type: "md",
      content_hash: "28e0bb429011ff5e",
      category: "sre",
      component: "incident-response",
      doc_type: "policy",
      source_url: "https://git.internal/sre/runbooks/blob/main/sre/node-drain.md",
      source_repository: "k8s-sre-runbooks",
      source_version: "v1.30",
      source_commit: "100cd84",
      spdx_license: "Apache-2.0",
      attribution: "SRE Governance Board",
      document_status: "indexed",
      indexed_chunk_count: 24,
      collection_name: "k8s-runbooks-v1",
      created_at: new Date(Date.now() - 40 * 24 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 5 * 24 * 3600 * 1000).toISOString(),
      last_indexed_at: new Date(Date.now() - 5 * 24 * 3600 * 1000).toISOString(),
      last_error: null
    },
    {
      document_id: "builtin_helm_rollback_guide",
      source: "runbooks/helm/release-rollback-procedure.md",
      title: "Helm Release Failure Recovery & Atomic Rollback Guide",
      file_type: "md",
      content_hash: "78da12bc90fa1400",
      category: "helm",
      component: "package-manager",
      doc_type: "runbook",
      source_url: null,
      source_repository: "k8s-sre-runbooks",
      source_version: "v3.12",
      source_commit: "78f23bc",
      spdx_license: "Apache-2.0",
      attribution: "Internal SRE Team",
      document_status: "indexed",
      indexed_chunk_count: 31,
      collection_name: "k8s-runbooks-v1",
      created_at: new Date(Date.now() - 60 * 24 * 3600 * 1000).toISOString(),
      updated_at: new Date(Date.now() - 10 * 24 * 3600 * 1000).toISOString(),
      last_indexed_at: new Date(Date.now() - 10 * 24 * 3600 * 1000).toISOString(),
      last_error: null
    }
  ];

  var DEMO_CATEGORIES = [
    { category: "kubernetes", document_count: 6, indexed_chunk_count: 215, status: "healthy" },
    { category: "helm", document_count: 3, indexed_chunk_count: 98, status: "healthy" },
    { category: "prometheus", document_count: 3, indexed_chunk_count: 112, status: "healthy" },
    { category: "sre", document_count: 2, indexed_chunk_count: 61, status: "healthy" }
  ];

  var DEMO_LEGACY_DOCS = [
    {
      document_id: "builtin_k8s_oom_troubleshooting",
      filename: "pod-oom-troubleshooting.md",
      file_type: "md",
      title: "Troubleshooting Pod Exit Code 137 and OOMKilled",
      storage_path: "src/advanced_rag/ingestion/sre_data/k8s_runbooks.py",
      source: "runbooks/kubernetes/pod-oom-troubleshooting.md",
      chunk_count: null,
      uploaded_at: null,
      status: "indexed",
      origin: "built-in"
    },
    {
      document_id: "builtin_ingress_502_playbook",
      filename: "ingress-502-bad-gateway.md",
      file_type: "md",
      title: "Ingress-NGINX 502 Bad Gateway Investigation Runbook",
      storage_path: "src/advanced_rag/ingestion/sre_data/k8s_runbooks.py",
      source: "runbooks/kubernetes/ingress-502-bad-gateway.md",
      chunk_count: null,
      uploaded_at: null,
      status: "indexed",
      origin: "built-in"
    },
    {
      document_id: "builtin_node_drain_procedure",
      filename: "node-drain-change-control.md",
      file_type: "md",
      title: "Node Draining & Cordoning Change Control Policy",
      storage_path: "src/advanced_rag/ingestion/sre_data/procedures_and_templates.py",
      source: "runbooks/sre/node-drain-change-control.md",
      chunk_count: null,
      uploaded_at: null,
      status: "indexed",
      origin: "built-in"
    },
    {
      document_id: "upload_f41a9982cd10",
      filename: "custom-prometheus-alerts.json",
      file_type: "json",
      title: "Custom SRE Alertmanager Notification Rules",
      storage_path: "uploads/upload_f41a9982cd10/custom-prometheus-alerts.json",
      source: "uploads/upload_f41a9982cd10/custom-prometheus-alerts.json",
      chunk_count: 14,
      uploaded_at: new Date(Date.now() - 48 * 3600 * 1000).toISOString(),
      status: "indexed",
      origin: "uploaded"
    }
  ];

  // 9-section RCA markdown response for exit code 137
  var RCA_137_ANSWER = [
    "### Incident Summary",
    "Pod `payment-processor-79d8c89b-x92zk` in namespace `prod` entered `CrashLoopBackOff` following repeated `OOMKilled` terminations with Linux exit code **137** (128 + 9 = SIGKILL).",
    "",
    "### Current Status",
    "The deployment `payment-processor` is running with **1 of 3** ready replicas. The affected pod has restarted 14 times, with restart backoff holding at 5 minutes.",
    "",
    "### What Is Happening?",
    "The container's memory usage exceeded its cgroup memory limit of `512Mi`. The Linux kernel Out-Of-Memory (OOM) killer dispatched a non-catchable `SIGKILL` to the JVM main process.",
    "",
    "| Pod Name | Namespace | Node | Restarts | Last State | Exit Code |",
    "|---|---|---|---|---|---|",
    "| payment-processor-79d8c89b-x92zk | prod | k8s-node-worker-01 | 14 | OOMKilled | 137 |",
    "| payment-processor-79d8c89b-pq4nm | prod | k8s-node-worker-02 | 2 | Running | 0 |",
    "",
    "### Root Cause",
    "A memory leak during high-volume batch settlement expansion in `SettlementBatch.expandBuffer()`. The JVM maximum heap (`-Xmx`) was not tuned relative to the cgroup memory limit, resulting in Java allocating off-heap memory while GC was paused.",
    "",
    "### Expected vs Actual Behaviour",
    "- **Expected:** Settlement workers process batches within a 380Mi working set, triggering generational GC without exceeding 512Mi.",
    "- **Actual:** Memory utilization steadily climaxes at 514Mi, triggering kernel cgroup termination.",
    "",
    "### Impact Analysis",
    "Payment processing throughput is degraded by **66%**. Incoming payment events are buffering in Kafka partition queues with an estimated lag of 14,200 messages.",
    "",
    "### Recommended Resolution",
    "1. **Immediate mitigation:** Increase container memory limit from `512Mi` to `1Gi` and set `-XX:MaxRAMPercentage=75.0`.",
    "2. Execute the following patch:",
    "```bash",
    "kubectl patch deployment payment-processor -n prod --type='json' -p='[",
    "  {\"op\": \"replace\", \"path\": \"/spec/template/spec/containers/0/resources/limits/memory\", \"value\": \"1Gi\"},",
    "  {\"op\": \"replace\", \"path\": \"/spec/template/spec/containers/0/resources/requests/memory\", \"value\": \"768Mi\"}",
    "]'",
    "```",
    "3. Trigger rolling restart once patched:",
    "```bash",
    "kubectl rollout restart deployment/payment-processor -n prod",
    "```",
    "",
    "### Verification",
    "Monitor pod container status and verify termination reason clears:",
    "```bash",
    "kubectl get pods -n prod -l app=payment-processor -w",
    "kubectl describe pod -n prod -l app=payment-processor | grep -A 3 'Last State'",
    "```",
    "",
    "### Related Knowledge",
    "- Runbook: `runbooks/kubernetes/pod-oom-troubleshooting.md` [1]",
    "- Incident Postmortem: `INC-104 Payment Processor OOM CrashLoop` [2]"
  ].join("\n");

  // 9-section RCA markdown response for Ingress 502
  var RCA_502_ANSWER = [
    "### Incident Summary",
    "Ingress-NGINX controller began emitting intermittent `502 Bad Gateway` responses immediately after deploying version `v1.9.0` of `checkout-api`.",
    "",
    "### Current Status",
    "Ingress traffic exhibits an error rate of 4.2% on `/api/v1/checkout`. Upstream targets are currently passing synthetic health checks.",
    "",
    "### What Is Happening?",
    "When a rolling update replaces existing pods, terminating pods receive `SIGTERM` and immediately drop incoming socket connections before Ingress-NGINX removes them from the upstream endpoint pool.",
    "",
    "| Component | Metric | Value | Threshold |",
    "|---|---|---|---|",
    "| Ingress-NGINX | 502 Rate | 4.2% | < 0.05% |",
    "| Upstream Endpoints | Endpoint Sync Lag | 1.8s | < 200ms |",
    "",
    "### Root Cause",
    "Lack of `preStop` hook on the pod container lifecycle. The application shuts down HTTP listeners instantly upon `SIGTERM` while Kubernetes endpoints controller propagation takes ~1.5s.",
    "",
    "### Expected vs Actual Behaviour",
    "- **Expected:** Graceful connection draining with 0 dropped client connections during rolling deployments.",
    "- **Actual:** In-flight HTTP requests dispatched to terminating containers yield `502 Bad Gateway`.",
    "",
    "### Impact Analysis",
    "Approximately 240 user checkout transactions were interrupted during the rolling update window.",
    "",
    "### Recommended Resolution",
    "1. Add a `preStop` sleep hook of 5 seconds to `checkout-api` deployment manifest:",
    "```yaml",
    "lifecycle:",
    "  preStop:",
    "    exec:",
    "      command: [\"/bin/sh\", \"-c\", \"sleep 5\"]",
    "```",
    "2. Ensure `readinessProbe` has an adequate `periodSeconds` setting (3s to 5s).",
    "",
    "### Verification",
    "Validate zero 502 errors during canary rollouts:",
    "```bash",
    "kubectl rollout restart deployment/checkout-api -n prod",
    "curl -I https://api.internal/api/v1/checkout",
    "```",
    "",
    "### Related Knowledge",
    "- Runbook: `runbooks/kubernetes/ingress-502-bad-gateway.md` [1]",
    "- Architecture Guideline: Zero-Downtime Deployment Lifecycle [2]"
  ].join("\n");

  // Node drain policy answer (vector route)
  var DRAIN_POLICY_ANSWER = [
    "According to the **Node Draining & Cordoning Change Control Policy** (`runbooks/sre/node-drain-change-control.md`), the following prerequisites and procedures must be satisfied before draining any production Kubernetes node:",
    "",
    "1. **Pre-Drain Verification:**",
    "   - Confirm cluster capacity headroom in the target availability zone (minimum 25% allocatable CPU/RAM).",
    "   - Verify that PodDisruptionBudgets (PDBs) are satisfied for all tier-1 services (`payment-processor`, `checkout-api`).",
    "   - Inspect whether any singleton pods (replicas = 1) or pods without controllers reside on the node.",
    "",
    "2. **Cordon the Node:**",
    "```bash",
    "kubectl cordon <node-name>",
    "```",
    "",
    "3. **Execute Drain with Safety Flags:**",
    "```bash",
    "kubectl drain <node-name> \\",
    "  --ignore-daemonsets \\",
    "  --delete-emptydir-data \\",
    "  --pod-selector='app!=payment-processor' \\",
    "  --timeout=300s",
    "```",
    "",
    "4. **Post-Drain Action:**",
    "   - Verify pod migration to alternate nodes with `kubectl get pods -o wide`.",
    "   - Notify the SRE incident bridge before hardware maintenance or decommissioning."
  ].join("\n");

  // Awaiting approval SQL proposal
  var SQL_PROPOSAL_FIXTURE = {
    sql: "SELECT severity, count(*) as incident_count, avg(duration_minutes) as avg_duration FROM incidents WHERE started_at >= '2026-06-01' GROUP BY severity ORDER BY incident_count DESC;",
    rationale: "Aggregates production cluster incidents by severity level since June 1, 2026 to answer incident frequency question.",
    tables: ["incidents"],
    read_only: true,
    approved: false,
    proposal_id: "prop-e8a21df904",
    sql_hash: "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    status: "pending",
    requested_at: new Date().toISOString(),
    expires_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(),
    decided_at: null,
    actor: null,
    rejection_reason: null,
    execution_started_at: null,
    execution_completed_at: null,
    columns: [],
    rows: [],
    row_count: 0,
    error: null,
    column_types: {},
    truncated: false,
    truncation_reason: null,
    page: 1,
    page_size: 50,
    total_rows: null,
    has_more: false,
    execution_duration_ms: 0.0,
    summary: ""
  };

  var SQL_EXECUTED_RESULT = {
    sql: "SELECT severity, count(*) as incident_count, round(avg(duration_minutes)::numeric, 1) as avg_duration FROM incidents WHERE started_at >= '2026-06-01' GROUP BY severity ORDER BY incident_count DESC;",
    rationale: "Aggregates production cluster incidents by severity level since June 1, 2026.",
    tables: ["incidents"],
    read_only: true,
    approved: true,
    proposal_id: "prop-e8a21df904",
    sql_hash: "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    status: "completed",
    requested_at: new Date(Date.now() - 30 * 1000).toISOString(),
    expires_at: new Date(Date.now() + 14 * 60 * 1000).toISOString(),
    decided_at: new Date().toISOString(),
    actor: "web_operator",
    rejection_reason: null,
    execution_started_at: new Date().toISOString(),
    execution_completed_at: new Date(Date.now() + 18).toISOString(),
    columns: ["severity", "incident_count", "avg_duration"],
    rows: [
      ["sev1", 2, 180.0],
      ["sev2", 3, 75.5],
      ["sev3", 1, 120.0]
    ],
    row_count: 3,
    error: null,
    column_types: { severity: "varchar", incident_count: "int8", avg_duration: "numeric" },
    truncated: false,
    truncation_reason: null,
    page: 1,
    page_size: 50,
    total_rows: 3,
    has_more: false,
    execution_duration_ms: 18.4,
    summary: "Found 3 severity groupings with a total of 6 recorded production incidents since June 2026."
  };

  // Expose fixtures to demo runtime
  global.DEMO_DATA = {
    HEALTH: DEMO_HEALTH,
    K8S_SUMMARY: DEMO_K8S_SUMMARY,
    RAW_PODS: DEMO_RAW_PODS,
    RAW_DEPLOYMENTS: DEMO_RAW_DEPLOYMENTS,
    RAW_EVENTS: DEMO_RAW_EVENTS,
    LOGS_SAMPLE: DEMO_LOGS_SAMPLE,
    INCIDENTS: DEMO_INCIDENTS,
    HISTORY: DEMO_HISTORY,
    APPROVAL_AUDIT: DEMO_APPROVAL_AUDIT,
    CACHE_STATS: DEMO_CACHE_STATS,
    KNOWLEDGE_STATS: DEMO_KNOWLEDGE_STATS,
    KNOWLEDGE_DOCUMENTS: DEMO_KNOWLEDGE_DOCUMENTS,
    CATEGORIES: DEMO_CATEGORIES,
    LEGACY_DOCS: DEMO_LEGACY_DOCS,
    RCA_137_ANSWER: RCA_137_ANSWER,
    RCA_502_ANSWER: RCA_502_ANSWER,
    DRAIN_POLICY_ANSWER: DRAIN_POLICY_ANSWER,
    SQL_PROPOSAL_FIXTURE: SQL_PROPOSAL_FIXTURE,
    SQL_EXECUTED_RESULT: SQL_EXECUTED_RESULT
  };
})(window);

