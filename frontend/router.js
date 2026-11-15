/**
 * Kubernetes SRE Query - Client-Side Hash Router
 * Supports hash routes while preserving query parameters (e.g. ?demo=1).
 */
(function (global) {
  "use strict";

  var ROUTES = {
    overview: { id: "panel-overview", title: "Kubernetes Operations Overview", breadcrumb: "Operations / Overview" },
    ask: { id: "panel-ask", title: "Ask Query", breadcrumb: "Intelligence / Ask Query" },
    cluster: { id: "panel-cluster", title: "Cluster Explorer", breadcrumb: "Cluster / Namespaces" },
    pods: { id: "panel-pods", title: "Pods & Workloads", breadcrumb: "Cluster / Pods" },
    deployments: { id: "panel-deployments", title: "Deployments", breadcrumb: "Cluster / Deployments" },
    events: { id: "panel-events", title: "Events & Logs", breadcrumb: "Cluster / Events & Logs" },
    incidents: { id: "panel-incidents", title: "Incident Management", breadcrumb: "Operations / Incidents" },
    lab: { id: "panel-lab", title: "Retrieval Lab", breadcrumb: "Intelligence / Retrieval Lab" },
    knowledge: { id: "panel-knowledge", title: "Knowledge Base", breadcrumb: "Intelligence / Knowledge Base" },
    history: { id: "panel-history", title: "Query History & Audit", breadcrumb: "Operations / Query History" },
    performance: { id: "panel-performance", title: "Cache & Performance", breadcrumb: "Operations / Cache & Performance" },
    settings: { id: "panel-settings", title: "Settings & System", breadcrumb: "System / Settings" }
  };

  var routeListeners = [];

  function getQueryString() {
    return window.location.search || "";
  }

  function getCurrentRoute() {
    var hash = window.location.hash || "";
    var match = hash.match(/^#\/([a-z0-9_-]+)/);
    if (match && ROUTES[match[1]]) {
      return match[1];
    }
    return "overview";
  }

  function navigateTo(routeName) {
    if (!ROUTES[routeName]) routeName = "overview";
    var query = getQueryString();
    var newHash = "#/" + routeName;
    if (window.location.hash !== newHash) {
      window.location.hash = newHash;
    } else {
      handleRoute();
    }
  }

  function handleRoute() {
    var route = getCurrentRoute();
    var routeConfig = ROUTES[route];

    // Update active nav items
    document.querySelectorAll(".sidebar-nav-link").forEach(function (link) {
      var target = link.getAttribute("data-route");
      var isActive = target === route;
      link.classList.toggle("is-active", isActive);
      if (isActive) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });

    // Update tab controls for backwards compatibility
    document.querySelectorAll(".tab").forEach(function (tab) {
      var tabName = tab.getAttribute("data-tab");
      var isActive = (route === "ask" && tabName === "ask") || (route === "lab" && tabName === "lab");
      tab.classList.toggle("is-active", isActive);
      tab.setAttribute("aria-selected", isActive ? "true" : "false");
    });

    // Toggle panels
    Object.keys(ROUTES).forEach(function (rKey) {
      var panel = document.getElementById(ROUTES[rKey].id);
      if (panel) {
        var isVisible = rKey === route;
        panel.classList.toggle("hidden", !isVisible);
      }
    });

    // Update header title and breadcrumbs
    var titleEl = document.getElementById("header-page-title");
    if (titleEl) titleEl.textContent = routeConfig.title;
    var breadcrumbEl = document.getElementById("header-breadcrumb");
    if (breadcrumbEl) breadcrumbEl.textContent = routeConfig.breadcrumb;

    // Notify listeners
    routeListeners.forEach(function (fn) {
      try {
        fn(route);
      } catch (e) {
        console.error("[ROUTER] Listener error:", e);
      }
    });
  }

  function onRoute(fn) {
    routeListeners.push(fn);
  }

  function init() {
    window.addEventListener("hashchange", handleRoute);

    // Intercept sidebar link clicks to keep query params intact
    document.querySelectorAll(".sidebar-nav-link").forEach(function (link) {
      link.addEventListener("click", function (e) {
        e.preventDefault();
        var route = link.getAttribute("data-route");
        if (route) navigateTo(route);
      });
    });

    // Initial route check
    if (!window.location.hash || !ROUTES[getCurrentRoute()]) {
      navigateTo("overview");
    } else {
      handleRoute();
    }
  }

  global.Router = {
    init: init,
    navigateTo: navigateTo,
    getCurrentRoute: getCurrentRoute,
    onRoute: onRoute,
    ROUTES: ROUTES
  };
})(window);

