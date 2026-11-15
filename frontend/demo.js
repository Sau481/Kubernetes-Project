/**
 * Kubernetes SRE Query - Demo Mode Interceptor
 * Replaces window.fetch when active. Guarantees zero outbound network requests.
 */
(function (global) {
  "use strict";

  var urlParams = new URLSearchParams(window.location.search);
  var isDemo = urlParams.get("demo") === "1" || Boolean(global.RAG_DEMO_MODE);
  var sim = urlParams.get("sim") || "";

  if (!isDemo) {
    global.__RAG_DEMO_ACTIVE__ = false;
    return;
  }

  global.__RAG_DEMO_ACTIVE__ = true;
  console.info("[DEMO MODE] Active. All outbound network traffic intercepted.");

  var D = global.DEMO_DATA;
  if (!D) {
    console.error("[DEMO MODE] Demo fixtures (demo-data.js) not loaded!");
    return;
  }

  // Mutable copy for in-memory uploads & deletions
  var memoryDocs = JSON.parse(JSON.stringify(D.LEGACY_DOCS));
  var memoryKnowledgeDocs = JSON.parse(JSON.stringify(D.KNOWLEDGE_DOCUMENTS));
  var memoryHistory = JSON.parse(JSON.stringify(D.HISTORY));
  var currentParkedThread = "demo-thread-99a12b";

  function makeResponse(body, status, headers) {
    var statusText = status === 200 || status === 201 ? "OK" : "Error";
    var bodyStr = typeof body === "string" ? body : JSON.stringify(body);
    var head = Object.assign(
      { "Content-Type": typeof body === "string" ? "text/plain" : "application/json" },
      headers || {}
    );
    return new Response(bodyStr, {
      status: status || 200,
      statusText: statusText,
      headers: head
    });
  }

  function simulateDelay(ms) {
    return new Promise(function (resolve) {
      setTimeout(resolve, ms);
    });
  }

  // Intercept window.fetch completely
  var originalFetch = window.fetch;
  window.fetch = async function (input, init) {
    var urlStr = typeof input === "string" ? input : input.url;
    var opts = init || {};
    var method = (opts.method || "GET").toUpperCase();

    // Parse URL (handle relative and absolute)
    var parsed;
    try {
      parsed = new URL(urlStr, window.location.origin);
    } catch (e) {
      parsed = new URL(window.location.origin + urlStr);
    }
    var pathname = parsed.pathname;
    var searchParams = parsed.searchParams;

    // Simulate network delay
    var latency = 200 + Math.floor(Math.random() * 250);
    await simulateDelay(latency);

    // Simulation switch: offline
    if (sim === "offline") {
      throw new TypeError("Failed to fetch (simulated network offline)");
    }

    // Simulation switch: k8s-down
    if (sim === "k8s-down" && pathname.startsWith("/k8s")) {
      return makeResponse(
        { detail: "Simulated Kubernetes API control plane timeout (sim=k8s-down)" },
        500
      );
    }

    // Simulation switch: db-down
    if (
      sim === "db-down" &&
      (pathname.startsWith("/incidents") ||
        pathname.startsWith("/history") ||
        pathname.startsWith("/approval/audit"))
    ) {
      return makeResponse(
        { detail: "Simulated PostgreSQL database connection failure (sim=db-down)" },
        500
      );
    }

    // Parse request body
    var requestBody = null;
    if (opts.body) {
      if (typeof opts.body === "string") {
        try {
          requestBody = JSON.parse(opts.body);
        } catch (e) {
          requestBody = opts.body;
        }
      } else {
        requestBody = opts.body; // e.g. FormData
      }
    }

    // Route matching
    try {
      // 1. GET /health
      if (method === "GET" && pathname === "/health") {
        return makeResponse(D.HEALTH);
      }

      // 2. GET /k8s/summary
      if (method === "GET" && pathname === "/k8s/summary") {
        var ns = searchParams.get("namespace");
        if (!ns) return makeResponse(D.K8S_SUMMARY);
        var filteredPods = D.K8S_SUMMARY.pods.filter(function (p) {
          return p.namespace === ns;
        });
        var filteredDeploys = D.K8S_SUMMARY.deployments.filter(function (d) {
          return d.namespace === ns;
        });
        var filteredEvents = D.K8S_SUMMARY.recent_events.filter(function (e) {
          return e.namespace === ns;
        });
        return makeResponse({
          total_pods: filteredPods.length,
          total_deployments: filteredDeploys.length,
          total_events: filteredEvents.length,
          pods: filteredPods,
          deployments: filteredDeploys,
          recent_events: filteredEvents
        });
      }

      // 3. GET /k8s/pods
      if (method === "GET" && pathname === "/k8s/pods") {
        var pNs = searchParams.get("namespace");
        var pods = pNs
          ? D.RAW_PODS.filter(function (p) {
              return p.metadata && p.metadata.namespace === pNs;
            })
          : D.RAW_PODS;
        return makeResponse(pods);
      }

      // 4. GET /k8s/deployments
      if (method === "GET" && pathname === "/k8s/deployments") {
        var dNs = searchParams.get("namespace");
        var deploys = dNs
          ? D.RAW_DEPLOYMENTS.filter(function (d) {
              return d.metadata && d.metadata.namespace === dNs;
            })
          : D.RAW_DEPLOYMENTS;
        return makeResponse(deploys);
      }

      // 5. GET /k8s/events
      if (method === "GET" && pathname === "/k8s/events") {
        var eNs = searchParams.get("namespace");
        var events = eNs
          ? D.RAW_EVENTS.filter(function (e) {
              return e.metadata && e.metadata.namespace === eNs;
            })
          : D.RAW_EVENTS;
        return makeResponse(events);
      }

      // 6. GET /k8s/pods/{ns}/{pod}/logs
      var logMatch = pathname.match(/^\/k8s\/pods\/([^/]+)\/([^/]+)\/logs$/);
      if (method === "GET" && logMatch) {
        var tail = searchParams.get("tail");
        var logText = D.LOGS_SAMPLE;
        if (tail) {
          var lines = logText.split("\n");
          logText = lines.slice(-Number(tail)).join("\n");
        }
        return makeResponse(logText, 200, { "Content-Type": "text/plain" });
      }

      // 7. GET /incidents
      if (method === "GET" && pathname === "/incidents") {
        var sSev = searchParams.get("severity");
        var sStatus = searchParams.get("status");
        var limit = Number(searchParams.get("limit") || 50);
        var incs = D.INCIDENTS.filter(function (inc) {
          if (sSev && inc.severity !== sSev) return false;
          if (sStatus && inc.resolution_status !== sStatus) return false;
          return true;
        }).slice(0, limit);
        return makeResponse(incs);
      }

      // 8. GET /history
      if (method === "GET" && pathname === "/history") {
        var threadId = searchParams.get("thread_id");
        var hLimit = Number(searchParams.get("limit") || 50);
        var hOffset = Number(searchParams.get("offset") || 0);
        var items = memoryHistory.filter(function (h) {
          if (threadId && h.thread_id !== threadId) return false;
          return true;
        });
        return makeResponse(items.slice(hOffset, hOffset + hLimit));
      }

      // 9. POST /history/{id}/feedback
      var feedbackMatch = pathname.match(/^\/history\/(\d+)\/feedback$/);
      if (method === "POST" && feedbackMatch) {
        var queryId = Number(feedbackMatch[1]);
        var fbRecord = memoryHistory.find(function (h) {
          return h.id === queryId;
        });
        if (!fbRecord) {
          return makeResponse({ detail: "Query ID not found" }, 404);
        }
        fbRecord.user_feedback = requestBody.feedback;
        fbRecord.feedback_notes = requestBody.notes || null;
        return makeResponse({
          status: "ok",
          query_id: queryId,
          feedback: requestBody.feedback
        });
      }

      // 10. GET /approval/audit
      if (method === "GET" && pathname === "/approval/audit") {
        return makeResponse(D.APPROVAL_AUDIT);
      }

      // 11. POST /retrieve
      if (method === "POST" && pathname === "/retrieve") {
        var q = (requestBody.query || "").toLowerCase();
        var rMode = requestBody.mode || "hybrid";
        var rFusion = rMode === "hybrid" ? requestBody.fusion || "weighted" : null;
        var rUseHyde = Boolean(requestBody.use_hyde);
        var rRerank = Boolean(requestBody.rerank);
        var topK = requestBody.top_k || 20;

        // Demonstrate both authoritative & score-only reranking notice paths
        var isAuthoritative = rRerank && !q.includes("score-only");

        var sampleHits = [
          {
            source: "runbooks/kubernetes/pod-oom-troubleshooting.md",
            section: "Exit Code 137 Detection & JVM CGroup Tuning",
            retrieval_score: 0.9412,
            rerank_score: rRerank ? 0.9782 : null,
            retrieval_rank: 2,
            text: "When a container terminates with exit code 137, inspect containerStatuses[].lastState.terminated. If reason is OOMKilled, Linux cgroup memory limit was breached. For JVM workloads, configure MaxRAMPercentage rather than static -Xmx."
          },
          {
            source: "runbooks/kubernetes/ingress-502-bad-gateway.md",
            section: "Upstream Endpoint Sync and PreStop Lifecycle Hooks",
            retrieval_score: 0.8876,
            rerank_score: rRerank ? 0.9315 : null,
            retrieval_rank: 1,
            text: "Intermittent 502 Bad Gateway responses during rollouts indicate that endpoints controller removal is asynchronous with SIGTERM signal processing. Always define a container preStop hook with sleep 5 to allow Ingress-NGINX routing update."
          },
          {
            source: "runbooks/sre/node-drain-change-control.md",
            section: "PDB Safeguards and Eviction Timeout Constraints",
            retrieval_score: 0.8341,
            rerank_score: rRerank ? 0.8622 : null,
            retrieval_rank: 4,
            text: "Executing kubectl drain triggers the Eviction API. If a PodDisruptionBudget has minAvailable equal to replicas, the drain will block indefinitely unless pod-selector or ignore-daemonsets are supplied."
          },
          {
            source: "runbooks/helm/release-rollback-procedure.md",
            section: "Atomic Rollbacks and Release Secret Verification",
            retrieval_score: 0.7925,
            rerank_score: rRerank ? 0.8109 : null,
            retrieval_rank: 3,
            text: "If a Helm upgrade fails post-install hooks, check helm status before running helm rollback. Always deploy with --atomic and --timeout 5m0s to auto-revert failed releases."
          }
        ];

        // Shuffle order if rerank is on to illustrate rank movement
        var orderedResults = sampleHits.slice(0, topK);
        if (rRerank) {
          orderedResults.sort(function (a, b) {
            return (b.rerank_score || 0) - (a.rerank_score || 0);
          });
        }

        return makeResponse({
          query: requestBody.query,
          mode: rMode,
          fusion: rFusion,
          category: requestBody.category || null,
          candidate_count: 50,
          result_count: orderedResults.length,
          hyde_document: rUseHyde
            ? "Hypothetical passage: To diagnose a container killed by exit code 137, analyze cgroup memory consumption, check dmesg for kernel OOM-killer messages, and inspect pod termination state in Kubernetes YAML."
            : null,
          reranked: rRerank,
          rerank_is_authoritative: isAuthoritative,
          ordered_by: isAuthoritative ? "rerank" : "retrieval",
          latency_ms: {
            total: 184.2,
            hyde: rUseHyde ? 64.1 : 0.0,
            rerank: rRerank ? 42.8 : 0.0
          },
          results: orderedResults
        });
      }

      // 12. GET /cache/stats
      if (method === "GET" && pathname === "/cache/stats") {
        return makeResponse(D.CACHE_STATS);
      }

      // 13. POST /cache/clear
      if (method === "POST" && pathname === "/cache/clear") {
        D.CACHE_STATS.answer_cache.count = 0;
        D.CACHE_STATS.answer_cache.hits = 0;
        return makeResponse({ status: "cleared" });
      }

      // 14. GET /api/knowledge/stats
      if (method === "GET" && pathname === "/api/knowledge/stats") {
        return makeResponse(D.KNOWLEDGE_STATS);
      }

      // 15. GET /api/knowledge/documents
      if (method === "GET" && pathname === "/api/knowledge/documents") {
        var page = Number(searchParams.get("page") || 1);
        var pageSize = Number(searchParams.get("page_size") || 20);
        var kCat = searchParams.get("category");
        var kItems = memoryKnowledgeDocs.filter(function (doc) {
          if (kCat && doc.category !== kCat) return false;
          return true;
        });
        var totalPages = Math.max(1, Math.ceil(kItems.length / pageSize));
        var paginated = kItems.slice((page - 1) * pageSize, page * pageSize);
        return makeResponse({
          items: paginated,
          total: kItems.length,
          page: page,
          page_size: pageSize,
          total_pages: totalPages
        });
      }

      // 16. GET /api/knowledge/documents/{id}
      var kDocMatch = pathname.match(/^\/api\/knowledge\/documents\/([^/]+)$/);
      if (method === "GET" && kDocMatch) {
        var docId = kDocMatch[1];
        var found = memoryKnowledgeDocs.find(function (d) {
          return d.document_id === docId;
        });
        if (!found) return makeResponse({ detail: "Document not found" }, 404);
        return makeResponse(found);
      }

      // 17. GET /api/knowledge/ingestion/status
      if (method === "GET" && pathname === "/api/knowledge/ingestion/status") {
        return makeResponse({
          current_operation_status: "idle",
          current_operation_type: "none",
          last_successful_ingestion: new Date(Date.now() - 3600 * 1000).toISOString(),
          last_attempted_ingestion: new Date(Date.now() - 3600 * 1000).toISOString(),
          last_sync_timestamp: new Date(Date.now() - 3600 * 1000).toISOString(),
          last_successful_reindexing: new Date(Date.now() - 24 * 3600 * 1000).toISOString(),
          last_failed_ingestion: null,
          latest_run_metrics: {
            successful_files: 14,
            failed_files: 0,
            total_chunks: 486
          }
        });
      }

      // 18. GET /api/knowledge/categories
      if (method === "GET" && pathname === "/api/knowledge/categories") {
        return makeResponse(D.CATEGORIES);
      }

      // 19. GET /documents
      if (method === "GET" && pathname === "/documents") {
        return makeResponse(memoryDocs);
      }

      // 20. POST /documents/upload
      if (method === "POST" && pathname === "/documents/upload") {
        // Inspect multipart upload
        var fileName = "uploaded-runbook.md";
        var docId = "upload_" + Math.random().toString(16).slice(2, 10);
        if (opts.body instanceof FormData) {
          var file = opts.body.get("file");
          if (file && file.name) fileName = file.name;
          var customId = opts.body.get("document_id");
          if (customId) docId = customId;
        }

        var allowedExts = [".md", ".markdown", ".pdf", ".docx", ".txt", ".csv", ".html", ".htm", ".json"];
        var hasValidExt = allowedExts.some(function (ext) {
          return fileName.toLowerCase().endsWith(ext);
        });
        if (!hasValidExt) {
          return makeResponse(
            { detail: "Unsupported file extension. Allowed: " + allowedExts.join(", ") },
            400
          );
        }

        var newDoc = {
          document_id: docId,
          filename: fileName,
          file_type: fileName.split(".").pop(),
          title: fileName.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " "),
          storage_path: "uploads/" + docId + "/" + fileName,
          source: "uploads/" + docId + "/" + fileName,
          chunk_count: 12,
          status: "indexed",
          origin: "uploaded",
          uploaded_at: new Date().toISOString()
        };
        memoryDocs.push(newDoc);

        return makeResponse(
          {
            document_id: docId,
            filename: fileName,
            file_type: newDoc.file_type,
            chunks_created: 12,
            ingestion_status: "success",
            message: "Document uploaded and indexed successfully"
          },
          201
        );
      }

      // 21. DELETE /documents/{id}
      var delDocMatch = pathname.match(/^\/documents\/([^/]+)$/);
      if (method === "DELETE" && delDocMatch) {
        var toDeleteId = delDocMatch[1];
        var existingIdx = memoryDocs.findIndex(function (d) {
          return d.document_id === toDeleteId;
        });
        if (existingIdx === -1) {
          return makeResponse({ detail: "Document ID not found" }, 404);
        }
        if (memoryDocs[existingIdx].origin === "built-in") {
          return makeResponse(
            { detail: "Built-in corpus documents cannot be deleted" },
            403
          );
        }
        memoryDocs.splice(existingIdx, 1);
        return makeResponse({
          document_id: toDeleteId,
          deleted_chunks: 14,
          message: "Document deleted successfully"
        });
      }

      // 22. POST /ask
      if (method === "POST" && pathname === "/ask") {
        var question = (requestBody.question || "").trim();
        var useLlm = requestBody.use_llm !== false;
        var qLower = question.toLowerCase();

        // Check for SQL routing keywords
        var isSqlQuestion =
          qLower.includes("how many") ||
          qLower.includes("sev1") ||
          qLower.includes("incident") ||
          qLower.includes("failed deployment") ||
          qLower.includes("which services had the most");

        if (isSqlQuestion && useLlm) {
          currentParkedThread = "demo-thread-" + Math.random().toString(16).slice(2, 10);
          return makeResponse({
            question: question,
            answer: "This question needs a database query. Review and approve the SQL to continue.",
            route: "sql",
            citations: [],
            sql: Object.assign({}, D.SQL_PROPOSAL_FIXTURE, {
              proposal_id: "prop-" + Math.random().toString(16).slice(2, 10)
            }),
            awaiting_approval: true,
            thread_id: currentParkedThread,
            cached: false,
            cache_kind: "none",
            extractive: false,
            guardrails: [
              { layer: "input_safety", passed: true, action: "allow", detail: "Query is safe." },
              { layer: "sql_readonly", passed: true, action: "allow", detail: "Read-only query validated." }
            ],
            blocked: false,
            trace: [
              { node: "route_query", detail: "classified as database question", elapsed_ms: 18 },
              { node: "sql_generation", detail: "synthesized SQL proposal", elapsed_ms: 320 },
              { node: "sql_approval", detail: "awaiting human approval", elapsed_ms: 2 }
            ],
            input_tokens: 412,
            output_tokens: 95,
            latency_ms: 340,
            external_search_used: false,
            external_search_provider: "",
            external_sources_count: 0,
            external_search_latency_ms: 0.0
          });
        }

        // Extractive without LLM
        if (!useLlm) {
          return makeResponse({
            question: question,
            answer:
              "**Verbatim excerpt from runbook (`pod-oom-troubleshooting.md`):**\n\n> When Linux cgroups report exit code 137, the kernel killed the container with SIGKILL due to memory constraint breach. Check JVM heap bounds with `MaxRAMPercentage`.\n\n*(Extractive mode active: no generative language model was invoked)*",
            route: "vector",
            citations: [
              {
                source: "runbooks/kubernetes/pod-oom-troubleshooting.md",
                title: "Pod Exit Code 137 Guide",
                section: "Kernel Termination Signals",
                score: 0.92,
                citation_id: 1,
                document_id: "builtin_k8s_oom_troubleshooting",
                doc_type: "runbook",
                referenced: true,
                source_type: "internal",
                url: null,
                provider: null,
                source_domain: null
              }
            ],
            sql: null,
            awaiting_approval: false,
            thread_id: null,
            cached: false,
            cache_kind: "none",
            extractive: true,
            guardrails: [
              { layer: "input_safety", passed: true, action: "allow", detail: "Pass" }
            ],
            blocked: false,
            trace: [
              { node: "retrieve_docs", detail: "found 4 relevant passages", elapsed_ms: 45 },
              { node: "extractive_synthesizer", detail: "quoted verbatim passages", elapsed_ms: 12 }
            ],
            input_tokens: 0,
            output_tokens: 0,
            latency_ms: 57,
            external_search_used: false,
            external_search_provider: "",
            external_sources_count: 0,
            external_search_latency_ms: 0.0
          });
        }

        // Check for blocked guardrail demonstration
        if (qLower.includes("drop table") || qLower.includes("rm -rf") || qLower.includes("exploit")) {
          return makeResponse({
            question: question,
            answer: "Request blocked by safety guardrails: destructive command or injection pattern detected.",
            route: "reject",
            citations: [],
            sql: null,
            awaiting_approval: false,
            thread_id: null,
            cached: false,
            cache_kind: "none",
            extractive: false,
            guardrails: [
              { layer: "destructive_command_check", passed: false, action: "block", detail: "Dangerous destructive pattern identified." }
            ],
            blocked: true,
            trace: [
              { node: "guardrail_layer", detail: "blocked request execution", elapsed_ms: 14 }
            ],
            input_tokens: 65,
            output_tokens: 0,
            latency_ms: 14,
            external_search_used: false,
            external_search_provider: "",
            external_sources_count: 0,
            external_search_latency_ms: 0.0
          });
        }

        // Standard 9-section RCA markdown responses
        var chosenAnswer = D.RCA_137_ANSWER;
        var chosenCitations = [
          {
            source: "runbooks/kubernetes/pod-oom-troubleshooting.md",
            title: "Pod Exit Code 137 Troubleshooting",
            section: "JVM CGroup Memory Configuration",
            score: 0.954,
            citation_id: 1,
            document_id: "builtin_k8s_oom_troubleshooting",
            doc_type: "runbook",
            referenced: true,
            source_type: "internal",
            url: null,
            provider: null,
            source_domain: null
          },
          {
            source: "incidents/INC-104.md",
            title: "INC-104 Payment Processor OOM CrashLoop Postmortem",
            section: "Root Cause Investigation",
            score: 0.892,
            citation_id: 2,
            document_id: "inc_104_postmortem",
            doc_type: "postmortem",
            referenced: true,
            source_type: "internal",
            url: null,
            provider: null,
            source_domain: null
          }
        ];

        if (qLower.includes("502") || qLower.includes("ingress")) {
          chosenAnswer = D.RCA_502_ANSWER;
          chosenCitations = [
            {
              source: "runbooks/kubernetes/ingress-502-bad-gateway.md",
              title: "Ingress 502 Bad Gateway Playbook",
              section: "PreStop Hooks and Upstream Draining",
              score: 0.938,
              citation_id: 1,
              document_id: "builtin_ingress_502_playbook",
              doc_type: "runbook",
              referenced: true,
              source_type: "internal",
              url: null,
              provider: null,
              source_domain: null
            }
          ];
        } else if (qLower.includes("drain") || qLower.includes("change control")) {
          chosenAnswer = D.DRAIN_POLICY_ANSWER;
          chosenCitations = [
            {
              source: "runbooks/sre/node-drain-change-control.md",
              title: "Node Draining Change Control Policy",
              section: "PDB Compliance Guidelines",
              score: 0.962,
              citation_id: 1,
              document_id: "builtin_node_drain_procedure",
              doc_type: "policy",
              referenced: true,
              source_type: "internal",
              url: null,
              provider: null,
              source_domain: null
            }
          ];
        }

        return makeResponse({
          question: question,
          answer: chosenAnswer,
          route: "both",
          citations: chosenCitations,
          sql: null,
          awaiting_approval: false,
          thread_id: null,
          cached: false,
          cache_kind: "none",
          extractive: false,
          guardrails: [
            { layer: "input_safety", passed: true, action: "allow", detail: "Input safety checks passed." },
            { layer: "hallucination_check", passed: true, action: "allow", detail: "Grounding verified against indexed runbooks." },
            { layer: "secret_redaction", passed: true, action: "skip", detail: "Vault integration disabled in demo mode." }
          ],
          blocked: false,
          trace: [
            { node: "input_guardrail", detail: "passed input verification", elapsed_ms: 22 },
            { node: "hybrid_retrieval", detail: "retrieved 8 chunks from Qdrant and BM25", elapsed_ms: 115 },
            { node: "cross_encoder_rerank", detail: "reranked candidate passages", elapsed_ms: 78 },
            { node: "synthesizer", detail: "generated structured RCA synthesis", elapsed_ms: 840 }
          ],
          input_tokens: 1840,
          output_tokens: 620,
          latency_ms: 1055,
          external_search_used: false,
          external_search_provider: "",
          external_sources_count: 0,
          external_search_latency_ms: 0.0
        });
      }

      // 23. POST /approve
      if (method === "POST" && pathname === "/approve") {
        var isApproved = Boolean(requestBody.approved);
        var reason = requestBody.reason || null;
        var proposalId = requestBody.proposal_id || "prop-e8a21df904";
        var tId = requestBody.thread_id || currentParkedThread;

        if (isApproved) {
          var execResult = Object.assign({}, D.SQL_EXECUTED_RESULT, {
            proposal_id: proposalId,
            status: "completed"
          });
          return makeResponse({
            question: "How many sev1 incidents did production clusters have since June 2026?",
            answer:
              "The approved query executed successfully in 18.4ms. A total of **6 production incidents** were recorded since June 1, 2026, comprising **2 critical SEV1**, **3 SEV2**, and **1 SEV3** incidents.",
            route: "sql",
            citations: [],
            sql: execResult,
            awaiting_approval: false,
            thread_id: tId,
            cached: false,
            cache_kind: "none",
            extractive: false,
            guardrails: [
              { layer: "sql_execution_guard", passed: true, action: "allow", detail: "Query completed with read-only constraint." }
            ],
            blocked: false,
            trace: [
              { node: "sql_execution", detail: "executed approved query on PostgreSQL", elapsed_ms: 18 },
              { node: "result_formatter", detail: "formatted table output", elapsed_ms: 8 }
            ],
            input_tokens: 280,
            output_tokens: 140,
            latency_ms: 26,
            external_search_used: false,
            external_search_provider: "",
            external_sources_count: 0,
            external_search_latency_ms: 0.0
          });
        } else {
          // Rejection path
          var rejProposal = Object.assign({}, D.SQL_PROPOSAL_FIXTURE, {
            proposal_id: proposalId,
            status: "rejected",
            rejection_reason: reason || "Rejected by user in Web UI",
            decided_at: new Date().toISOString()
          });
          return makeResponse({
            question: "How many sev1 incidents did production clusters have since June 2026?",
            answer: "SQL proposal was rejected by operator: " + (reason || "Rejected by user in Web UI") + ". No database query was executed.",
            route: "sql",
            citations: [],
            sql: rejProposal,
            awaiting_approval: false,
            thread_id: tId,
            cached: false,
            cache_kind: "none",
            extractive: false,
            guardrails: [],
            blocked: false,
            trace: [
              { node: "sql_approval", detail: "operator rejected proposed query", elapsed_ms: 6 }
            ],
            input_tokens: 110,
            output_tokens: 45,
            latency_ms: 6,
            external_search_used: false,
            external_search_provider: "",
            external_sources_count: 0,
            external_search_latency_ms: 0.0
          });
        }
      }

      // No fixture matched - STRICT 404 for demo mode guarantee
      console.warn("[DEMO MODE] No fixture for: " + method + " " + pathname);
      return makeResponse(
        { detail: "demo: no fixture for " + method + " " + pathname },
        404
      );
    } catch (err) {
      console.error("[DEMO MODE] Router exception:", err);
      return makeResponse({ detail: "Demo router error: " + err.message }, 500);
    }
  };
})(window);

