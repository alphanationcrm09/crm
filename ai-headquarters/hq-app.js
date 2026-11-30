(() => {
  "use strict";

  const DEPARTMENTS = [
    { id: "ceo", n: "01", name: "CEO", subtitle: "Company direction & coordination", purpose: "Coordinates priorities across Alpha Nation, checks evidence, assigns work and gives the owner a factual daily briefing.", responsibilities: ["Coordinate all department work and operating priorities", "Review real reports, exceptions and approval requests", "Track progress toward the 100 qualified-lead monthly goal", "Keep paid spend, regulated actions and customer contact behind approval gates"] },
    { id: "marketing", n: "02", name: "Marketing & Growth", subtitle: "SEO, content & organic visibility", purpose: "Improves Alpha Nation's search visibility and organic customer acquisition across all existing campaigns.", responsibilities: ["Run technical and on-page SEO audits", "Research search intent for every campaign", "Prepare original educational articles and content calendars", "Improve landing pages and organic social distribution", "Track Google and AI-search discovery without promising rankings"] },
    { id: "acquisition", n: "03", name: "Sales & Acquisition", subtitle: "Consumer leads & licensed-agent handoff", purpose: "Turns website interest into complete, consented inquiries and routes qualified inquiries to the correct licensed human team.", responsibilities: ["Maintain campaign-specific intake and qualification rules", "Check consent, completeness and duplicate submissions", "Measure qualified leads by source and campaign", "Route only to an appropriately licensed service team", "Track agent outcomes and lead conversion"] },
    { id: "operations", n: "04", name: "Operations", subtitle: "Workflow & lead delivery", purpose: "Keeps lead handling, CRM routing, daily workflows and exception queues reliable.", responsibilities: ["Monitor website-to-CRM delivery", "Track pending, failed and duplicate lead syncs", "Maintain documented workflow ownership and retry rules", "Prepare service handoff and issue queues"] },
    { id: "finance", n: "05", name: "Finance", subtitle: "Costs & acquisition performance", purpose: "Tracks actual operating costs and the economics of organic customer acquisition without inventing missing numbers.", responsibilities: ["Track actual marketing and hosting costs", "Measure cost per inquiry and qualified lead when data exists", "Compare qualified leads and agent outcomes by campaign", "Flag missing financial inputs instead of estimating them"] },
    { id: "technology", n: "06", name: "Technology", subtitle: "Website, CRM & system reliability", purpose: "Maintains integrations, local AI automation, website health, security controls, tests and recovery.", responsibilities: ["Monitor website and CRM integrations", "Run technical health and SEO checks", "Maintain secure local AI and startup automation", "Test retries, logs, backups and rollback paths"] },
    { id: "customer_care", n: "07", name: "Customer Care", subtitle: "Website visitor assistance", purpose: "Provides approved first-line answers, collects the visitor's stated needs and hands complex questions to a human.", responsibilities: ["Use the approved campaign knowledge base", "Answer general process questions without coverage promises", "Collect only required details and contact consent", "Escalate coverage, Medicare and financial questions to qualified humans"] },
    { id: "compliance", n: "08", name: "Compliance & QA", subtitle: "Consent, claims & quality control", purpose: "Checks marketing content, consent evidence, licensing boundaries and visitor guidance before sensitive actions.", responsibilities: ["Review insurance and regulated-service marketing claims", "Check contact consent, opt-outs and source records", "Require license verification before agent routing", "Flag state-specific or legal questions for qualified review", "Keep audit records and block unsafe automation"] },
  ];

  const $ = (id) => document.getElementById(id);
  const state = { activity: [], tasks: [], status: null, seo: null, daily: null, connections: { crm: false, website: false }, lastRefresh: null };

  function el(tag, className, value) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined && value !== null) node.textContent = String(value);
    return node;
  }

  function createNavButton(target, index, label, parent) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.page = target;
    const number = el("span", "nav-index", index || "•");
    const text = el("span", "nav-label", label);
    button.append(number, text);
    button.addEventListener("click", () => showPage(target));
    parent.append(button);
    return button;
  }

  function buildApp() {
    const shell = document.querySelector(".shell");
    const oldTop = shell?.querySelector(":scope > .top");
    const brand = oldTop?.querySelector(".brand");
    const pages = $("hq-pages");
    if (!shell || !pages || $("alphaHqApp")) return;

    const app = el("div", "hq-app");
    app.id = "alphaHqApp";
    const sidebar = el("aside", "hq-sidebar");
    const brandSlot = el("div", "hq-brand-slot");
    if (brand) brandSlot.append(brand);
    sidebar.append(brandSlot);

    const nav = el("nav", "hq-nav");
    sidebar.append(el("div", "hq-side-label", "Command centre"));
    createNavButton("dashboard", "01", "Overview", nav);
    createNavButton("departments", "02", "Departments", nav);
    sidebar.append(nav);

    sidebar.append(el("div", "hq-side-label", "Departments"));
    const deptNav = el("nav", "hq-nav");
    DEPARTMENTS.forEach((item) => createNavButton("dept-" + item.id, item.n, item.name, deptNav));
    sidebar.append(deptNav);

    sidebar.append(el("div", "hq-side-label", "Intelligence"));
    const intelligence = el("nav", "hq-nav");
    createNavButton("activity", "A", "Activity log", intelligence);
    createNavButton("tasks", "T", "Work queue", intelligence);
    createNavButton("reports", "R", "Reports", intelligence);
    createNavButton("settings", "S", "Settings", intelligence);
    sidebar.append(intelligence);

    sidebar.append(el("div", "hq-side-label", "Business systems"));
    const systems = el("nav", "hq-nav");
    createNavButton("crm", "C", "CRM", systems);
    createNavButton("website", "W", "Website", systems);
    createNavButton("connections", "I", "Connections", systems);
    createNavButton("local-ai", "L", "Local AI", systems);
    sidebar.append(systems);
    const bottom = el("div", "hq-sidebar-bottom");
    bottom.append(el("div", "hq-owner-mark", "OWNER ACCESS"));
    const ownerText = el("div", "hq-owner-text", "Private Alpha Nation workspace");
    ownerText.style.marginTop = "7px";
    bottom.append(ownerText);
    sidebar.append(bottom);

    const main = el("main", "hq-main");
    const topbar = el("header", "hq-topbar");
    topbar.append(el("div", "hq-breadcrumb", "ALPHA NATION  /  INTELLIGENCE HQ"));
    const topRight = el("div", "hq-topbar-right");
    const refreshLabel = el("span", "", "SYSTEM SNAPSHOT");
    refreshLabel.id = "hqSnapshotTime";
    const ownerPill = el("span", "hq-owner-pill", "OWNER COMMAND CENTRE");
    topRight.append(refreshLabel, ownerPill);
    topbar.append(topRight);
    main.append(topbar);

    const host = el("div", "hq-pagehost");
    host.append(pages);
    main.append(host);
    app.append(sidebar, main);
    shell.prepend(app);

    const oldNav = shell.querySelector(":scope > .navbar");
    if (oldNav) oldNav.hidden = true;
    const oldFooter = shell.querySelector(":scope > .footer");
    if (oldFooter) oldFooter.hidden = true;

    addNewPages(pages);
    buildOverview();
    buildDepartmentPages();
    buildActivityPage();
    buildTasksPage();
    buildReportsPage();
    buildDepartmentsPage();
    buildSettingsPage();
    showPage("dashboard");
  }

  function addNewPages(host) {
    const ids = ["departments", "activity", "tasks", "reports", "settings", ...DEPARTMENTS.map((d) => "dept-" + d.id)];
    for (const id of ids) {
      if (!$("page-" + id)) {
        const page = el("section", "hq-page");
        page.id = "page-" + id;
        host.append(page);
      }
    }
  }

  function pageHeader(kicker, title, description, rightText) {
    const header = el("header", "hq-page-head");
    const left = document.createElement("div");
    left.append(el("div", "hq-kicker", kicker), el("h1", "", title), el("p", "", description));
    header.append(left);
    if (rightText) header.append(el("div", "hq-page-badge", rightText));
    return header;
  }

  function buildOverview() {
    const page = $("page-dashboard");
    page.replaceChildren();
    const welcome = el("section", "hq-welcome");
    const copy = document.createElement("div");
    copy.append(el("div", "hq-kicker", "PRIVATE OWNER COMMAND CENTRE"));
    copy.append(el("h1", "", "Hey Khanum, welcome!"));
    copy.append(el("p", "", "Your customer acquisition operation, at a glance."));
    const date = el("div", "hq-date", new Date().toLocaleDateString(undefined, { weekday: "long", year: "numeric", month: "long", day: "numeric" }));
    date.id = "hqToday";
    welcome.append(copy, date);
    page.append(welcome);

    const metrics = el("div", "hq-metrics");
    [
      ["08", "Departments", "hqMetricDepartments"],
      ["—", "AI roles available", "hqMetricRoles"],
      ["—", "Connected systems", "hqMetricConnections"],
      ["—", "Today's work", "hqMetricToday"],
    ].forEach(([value, label, id]) => {
      const cell = el("div", "hq-metric");
      const strong = el("strong", "", value); strong.id = id;
      cell.append(strong, el("span", "", label));
      metrics.append(cell);
    });
    page.append(metrics);

    const head = el("div", "hq-section-head");
    head.append(el("h2", "", "Departments"), el("small", "", "Eight dedicated workspaces · select to open"));
    page.append(head);
    const grid = el("div", "hq-dept-grid");
    grid.id = "hqDepartmentGrid";
    DEPARTMENTS.forEach((item) => grid.append(makeDepartmentCard(item)));
    page.append(grid);

    const lower = el("div", "hq-overview-grid");
    const work = el("section", "hq-panel");
    const workHead = el("div", "hq-panel-head");
    workHead.append(el("h3", "", "Today's work"), el("span", "", "Verified local activity"));
    work.append(workHead);
    const counts = el("div", "hq-work-counts");
    [
      ["—", "Completed", "hqWorkCompleted", "complete"],
      ["—", "In progress", "hqWorkRunning", "running"],
      ["—", "Needs attention", "hqWorkAttention", "attention"],
    ].forEach(([value, label, id, cls]) => {
      const cell = el("div", "hq-work-count " + cls);
      const number = el("strong", "", value); number.id = id;
      cell.append(number, el("span", "", label)); counts.append(cell);
    });
    work.append(counts);
    const note = el("div", "hq-empty", "Counts appear after the local automation service records real work.");
    note.id = "hqWorkNote";
    work.append(note);

    const activityPanel = el("section", "hq-panel");
    const activityHead = el("div", "hq-panel-head");
    activityHead.append(el("h3", "", "AI activity"), el("span", "", "Latest recorded work"));
    activityPanel.append(activityHead);
    const activityList = el("div", "hq-list");
    activityList.id = "hqOverviewActivity";
    activityPanel.append(activityList);
    lower.append(work, activityPanel);
    page.append(lower);

    const attention = el("section", "hq-panel");
    attention.style.marginTop = "13px";
    const attentionHead = el("div", "hq-panel-head");
    attentionHead.append(el("h3", "", "Needs your attention"), el("span", "", "Only real exceptions"));
    attention.append(attentionHead);
    const attentionList = el("div", "hq-list"); attentionList.id = "hqAttentionList";
    attention.append(attentionList);
    page.append(attention);
  }

  function makeDepartmentCard(item) {
    const card = el("a", "hq-dept-card");
    card.href = "#dept-" + item.id;
    card.addEventListener("click", (event) => { event.preventDefault(); showPage("dept-" + item.id); });
    const top = el("div", "hq-dept-top");
    top.append(el("span", "", item.n), el("span", "hq-dept-arrow", "↗"));
    const body = document.createElement("div");
    body.append(el("strong", "", item.name), el("small", "", item.subtitle));
    card.append(top, body);
    return card;
  }

  function buildDepartmentsPage() {
    const page = $("page-departments");
    page.append(pageHeader("WORKSPACES", "Department directory", "Each department has its own page, tasks, reports and recorded activity.", "08 DEPARTMENTS"));
    const grid = el("div", "hq-dept-grid");
    DEPARTMENTS.forEach((item) => grid.append(makeDepartmentCard(item)));
    page.append(grid);
  }

  function buildDepartmentPages() {
    for (const item of DEPARTMENTS) {
      const page = $("page-dept-" + item.id);
      page.append(pageHeader("DEPARTMENT " + item.n, item.name, item.purpose, "SPECIALIST WORKSPACE"));
      const summary = el("div", "hq-summary-strip");
      [
        ["—", "AI role status", "dept-status-" + item.id],
        ["0", "Recorded activities", "dept-activity-" + item.id],
        ["0", "Open tasks", "dept-tasks-" + item.id],
      ].forEach(([value, label, id]) => {
        const cell = el("div", "hq-summary-cell");
        const strong = el("strong", "", value); strong.id = id;
        cell.append(strong, el("span", "", label)); summary.append(cell);
      });
      page.append(summary);
      const columns = el("div", "hq-dept-detail-grid");
      const responsibilities = el("section", "hq-panel");
      const head = el("div", "hq-panel-head");
      head.append(el("h3", "", "Department responsibilities"), el("span", "", "Defined scope"));
      responsibilities.append(head);
      const list = el("div", "hq-responsibility-list");
      item.responsibilities.forEach((description) => list.append(el("div", "hq-responsibility", description)));
      responsibilities.append(list);
      const activity = el("section", "hq-panel");
      const activityHead = el("div", "hq-panel-head");
      activityHead.append(el("h3", "", "Recent department activity"), el("span", "", "Recorded only"));
      activity.append(activityHead);
      const activityList = el("div", "hq-list"); activityList.id = "dept-feed-" + item.id;
      activity.append(activityList);
      columns.append(responsibilities, activity);
      page.append(columns);
      const note = el("div", "hq-toolbar-note", "Automation is reported as active only while the laptop scheduler heartbeat is fresh. Planned work is not shown as completed work.");
      page.append(note);
    }
  }

  function buildActivityPage() {
    const page = $("page-activity");
    page.append(pageHeader("AUDIT TRAIL", "Activity log", "A chronological record of local automation jobs, results, retries and failures.", "FACTUAL RECORD"));
    const panel = el("section", "hq-panel");
    const head = el("div", "hq-panel-head"); head.append(el("h3", "", "Recorded events"), el("span", "", "Newest first"));
    const list = el("div", "hq-list"); list.id = "hqFullActivity";
    panel.append(head, list); page.append(panel);
  }

  function buildTasksPage() {
    const page = $("page-tasks");
    page.append(pageHeader("WORK REGISTER", "Tasks & automation", "Tasks and scheduled jobs recorded by the local Alpha Nation automation service. No manual daily commands are required.", "LIVE WHEN CONNECTED"));
    const panel = el("section", "hq-panel");
    const head = el("div", "hq-panel-head"); head.append(el("h3", "", "Local task register"), el("span", "", "No demo tasks"));
    const list = el("div", "hq-list"); list.id = "hqTaskList";
    panel.append(head, list); page.append(panel);
    const info = el("div", "hq-toolbar-note", "The first automation jobs are read-only SEO checks, website availability monitoring, unpublished educational content drafts and factual daily reports. Public publishing and CRM writes stay disabled until their integrations and compliance gates are verified.");
    page.append(info);
  }

  function buildReportsPage() {
    const page = $("page-reports");
    page.append(pageHeader("PERFORMANCE INTELLIGENCE", "Reports", "Website health, technical SEO findings and daily operating summaries.", "SOURCE-VERIFIED"));
    const seo = el("section", "hq-panel");
    const seoHead = el("div", "hq-panel-head"); seoHead.append(el("h3", "", "Technical SEO report"), el("span", "", "Public site crawl"));
    const seoSummary = el("div", "hq-summary-strip"); seoSummary.id = "hqSeoSummary";
    const findings = el("div", "hq-findings"); findings.id = "hqSeoFindings";
    seo.append(seoHead, seoSummary, findings);
    const daily = el("section", "hq-panel"); daily.style.marginTop = "12px";
    const dailyHead = el("div", "hq-panel-head"); dailyHead.append(el("h3", "", "Daily owner report"), el("span", "", "Local automation"));
    const dailyBody = el("div", "hq-list"); dailyBody.id = "hqDailyReport";
    daily.append(dailyHead, dailyBody);
    page.append(seo, daily);
  }

  function buildSettingsPage() {
    const page = $("page-settings");
    page.append(pageHeader("SYSTEM POLICY", "Automation settings", "Current execution boundaries and platform requirements.", "OWNER CONTROL"));
    const panel = el("section", "hq-panel");
    const head = el("div", "hq-panel-head"); head.append(el("h3", "", "Safety boundaries"), el("span", "", "Enforced in the first automation phase"));
    panel.append(head);
    [
      "SEO crawls read public pages only; they do not submit forms or access admin.",
      "Educational content is generated as an unpublished local draft and receives compliance review.",
      "Customer data is not sent to the local language model.",
      "CRM lead writes, public publishing, outbound messages and paid spend remain disabled until their dedicated integrations pass tests.",
      "Only a fresh local scheduler heartbeat is shown as active.",
      "The original Alpha Wolf logo and existing CRM/website systems remain in place."
    ].forEach(text => panel.append(el("div", "hq-responsibility", text)));
    page.append(panel);
  }

  function showPage(name) {
    const target = $("page-" + name);
    if (!target) return;
    document.querySelectorAll("#hq-pages .hq-page").forEach((page) => page.classList.toggle("active", page === target));
    document.querySelectorAll(".hq-nav button[data-page]").forEach((button) => {
      if (button.dataset.page === name) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    const crumb = document.querySelector(".hq-breadcrumb");
    if (crumb) crumb.textContent = "ALPHA NATION  /  " + (DEPARTMENTS.find((d) => "dept-" + d.id === name)?.name || name.replaceAll("-", " ").toUpperCase());
    history.replaceState(null, "", "#" + name);
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (name === "reports") renderReports();
    if (name === "activity") renderActivity();
    if (name === "tasks") renderTasks();
  }

  function tokenValue() {
    const input = $("bridgeToken");
    return (input?.value || sessionStorage.getItem("alphaNationHQ.bridgeToken.v1") || "").trim();
  }

  async function localApi(path) {
    const token = tokenValue();
    if (token.length < 32) throw new Error("Local AI access has not been connected in this browser tab.");
    const response = await fetch("http://127.0.0.1:8765" + path, {
      method: "GET",
      cache: "no-store",
      headers: { "Authorization": "Bearer " + token, "Accept": "application/json" },
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.error || "Local automation data is unavailable.");
    return payload;
  }

  function timeLabel(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function dateLabel(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
  }

  function listRow(item, full = false) {
    const row = el("div", "hq-list-row");
    row.append(el("div", "hq-list-time", timeLabel(item.at || item.created_at || item.updated_at)));
    const main = el("div", "hq-list-main");
    main.append(el("strong", "", item.summary || item.description || item.event || "Recorded activity"));
    const detail = item.department ? item.department.replaceAll("_", " ") : (item.risk || item.status || "");
    main.append(el("small", "", [detail, item.details?.campaign, item.details?.report_file].filter(Boolean).join(" · ") || (item.error ? "Error type: " + item.error : "")));
    row.append(main);
    const status = item.status || (String(item.event || "").includes("failed") ? "failed" : (String(item.event || "").includes("completed") || String(item.event || "").includes("created") || String(item.event || "").includes("generated") ? "recorded" : "logged"));
    row.append(el("span", "hq-status " + (status === "failed" ? "error" : (status === "completed" || status === "recorded" ? "ok" : "")), status));
    return row;
  }

  function emptyMessage(node, message) {
    node.replaceChildren(el("div", "hq-empty", message));
  }

  function renderActivity() {
    const latest = state.activity.slice(0, 100);
    const overview = $("hqOverviewActivity");
    const full = $("hqFullActivity");
    [overview, full].filter(Boolean).forEach((node) => {
      node.replaceChildren();
      if (!latest.length) return emptyMessage(node, "No automation activity has been recorded yet.");
      latest.slice(0, node === overview ? 6 : 100).forEach((item) => node.append(listRow(item)));
    });
    for (const dept of DEPARTMENTS) {
      const target = $("dept-feed-" + dept.id);
      if (!target) continue;
      const rows = state.activity.filter((item) => item.department === dept.id || (dept.id === "marketing" && item.department === "marketing"));
      target.replaceChildren();
      if (!rows.length) emptyMessage(target, "No recorded work for this department yet.");
      else rows.slice(0, 6).forEach((item) => target.append(listRow(item)));
      const count = $("dept-activity-" + dept.id);
      if (count) count.textContent = String(rows.length);
    }
    const attention = $("hqAttentionList");
    if (attention) {
      const failures = state.activity.filter((item) => String(item.event || "").includes("failed") || item.status === "failed").slice(0, 5);
      attention.replaceChildren();
      if (!failures.length) emptyMessage(attention, "No recorded automation failures or blocked items.");
      else failures.forEach((item) => attention.append(listRow(item)));
    }
  }

  function renderTasks() {
    const list = $("hqTaskList");
    if (!list) return;
    list.replaceChildren();
    if (!state.tasks.length) return emptyMessage(list, "No owner tasks are waiting in the local task register. Scheduled automation runs are listed in the Activity Log.");
    state.tasks.slice().reverse().forEach((task) => list.append(listRow(task)));
    for (const dept of DEPARTMENTS) {
      const count = $("dept-tasks-" + dept.id);
      if (count) count.textContent = String(state.tasks.filter((task) => task.department === dept.id).length);
    }
  }

  function renderReports() {
    const seoSummary = $("hqSeoSummary");
    const findings = $("hqSeoFindings");
    if (seoSummary) {
      seoSummary.replaceChildren();
      const data = state.seo?.summary;
      if (!state.seo?.available || !data) {
        seoSummary.append(el("div", "hq-empty", "No technical SEO report has been recorded yet."));
      } else {
        [
          [data.pages_returning_200 ?? "—", "Pages returning HTTP 200"],
          [data.pages_with_errors ?? "—", "Pages with errors"],
          [data.average_on_page_check_score ?? "—", "Rule-based page checks"],
        ].forEach(([value, label]) => {
          const cell = el("div", "hq-summary-cell");
          cell.append(el("strong", "", value), el("span", "", label)); seoSummary.append(cell);
        });
      }
    }
    if (findings) {
      findings.replaceChildren();
      const rows = state.seo?.findings || [];
      if (!rows.length) emptyMessage(findings, state.seo?.available ? "No rule-based findings were returned in the latest crawl." : "SEO report is not available.");
      else rows.slice(0, 40).forEach((finding) => {
        const card = el("div", "hq-finding");
        card.append(el("strong", "", finding.severity || "Finding"));
        card.append(el("span", "", finding.issue || "Review this item."));
        if (finding.url) card.append(el("small", "", finding.url));
        findings.append(card);
      });
    }
    const daily = $("hqDailyReport");
    if (daily) {
      daily.replaceChildren();
      const report = state.daily?.report;
      if (!report) emptyMessage(daily, "Daily owner report has not been generated yet.");
      else {
        const metrics = report.automation || {};
        [
          ["Report generated", dateLabel(report.generated_at_utc || state.daily.generated_at)],
          ["Local tasks", report.total_tasks ?? 0],
          ["Unpublished content drafts", metrics.content_drafts_unpublished ?? 0],
          ["CRM writes executed", metrics.crm_writes ?? 0],
          ["Customer messages sent", metrics.customer_messages_sent ?? 0],
          ["Publications", metrics.website_publications ?? 0],
        ].forEach(([label, value]) => {
          const row = el("div", "hq-list-row");
          row.append(el("div", "hq-list-time", "REPORT"));
          const main = el("div", "hq-list-main"); main.append(el("strong", "", label)); row.append(main);
          row.append(el("span", "hq-status", value));
          daily.append(row);
        });
      }
    }
  }

  function renderState() {
    const modelReady = Boolean(state.status?.model?.model_available);
    const roles = modelReady ? (state.status?.agents_registered || 8) : 1;
    const rolesValue = $("hqMetricRoles");
    if (rolesValue) rolesValue.textContent = roles + " / 8";
    const connectionCount = Object.values(state.connections).filter(Boolean).length;
    const connectionMetric = $("hqMetricConnections");
    if (connectionMetric) connectionMetric.textContent = String(connectionCount);
    const today = new Date();
    const isToday = (item) => {
      const stamp = item.at || item.created_at || item.updated_at;
      if (!stamp) return false;
      const parsed = new Date(stamp);
      return !Number.isNaN(parsed.getTime()) && parsed.toDateString() === today.toDateString();
    };
    const todayActivity = state.activity.filter(isToday);
    const todayTasks = state.tasks.filter(isToday);
    const workMetric = $("hqMetricToday");
    if (workMetric) workMetric.textContent = String(todayActivity.length + todayTasks.length);

    const automation = state.status?.automation || {};
    const completed = todayActivity.filter((x) => /completed|created|generated/.test(String(x.event || ""))).length;
    const failed = todayActivity.filter((x) => /failed|error/.test(String(x.event || ""))).length;
    const queued = state.tasks.filter((x) => ["queued", "awaiting_approval", "blocked"].includes(x.status)).length;
    const running = automation.running_job ? 1 : 0;
    if ($("hqWorkCompleted")) $("hqWorkCompleted").textContent = String(completed);
    if ($("hqWorkRunning")) $("hqWorkRunning").textContent = String(running);
    if ($("hqWorkAttention")) $("hqWorkAttention").textContent = String(queued + failed);
    if ($("hqWorkNote")) {
      const last = automation.last_heartbeat ? dateLabel(automation.last_heartbeat) : "not running";
      $("hqWorkNote").textContent = "Local scheduler: " + (automation.active ? "active" : "offline") + " · Last heartbeat: " + last;
    }
    const snapshot = $("hqSnapshotTime");
    if (snapshot) snapshot.textContent = "UPDATED " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    for (const dept of DEPARTMENTS) {
      const node = $("dept-status-" + dept.id);
      if (node) node.textContent = dept.id === "ceo" || modelReady ? (automation.active ? "Automation online" : "Role available · scheduler offline") : "Role registered · local model offline";
    }
  }

  async function refreshAll() {
    const token = tokenValue();
    if (!token || token.length < 32) {
      renderState();
      renderActivity();
      renderTasks();
      renderReports();
      return;
    }
    try {
      const [status, activity, tasks, seo, daily] = await Promise.all([
        localApi("/status"), localApi("/activity"), localApi("/tasks"), localApi("/reports/seo"), localApi("/reports/daily"),
      ]);
      state.status = status;
      state.activity = Array.isArray(activity.activity) ? activity.activity : [];
      state.tasks = Array.isArray(tasks.tasks) ? tasks.tasks : [];
      state.seo = seo;
      state.daily = daily;
      state.lastRefresh = new Date().toISOString();
      renderState();
      renderActivity();
      renderTasks();
      renderReports();
    } catch (error) {
      state.status = null;
      renderState();
      if ($("hqWorkNote")) $("hqWorkNote").textContent = "Local automation data unavailable: " + (error.message || "connection error");
    }
  }

  function setupConnectionListeners() {
    window.addEventListener("alpha-hq-connection-state", (event) => {
      state.connections = { crm: Boolean(event.detail?.connected?.crm), website: Boolean(event.detail?.connected?.website) };
      const node = $("hqMetricConnections");
      if (node) node.textContent = String(Object.values(state.connections).filter(Boolean).length);
    });
  }

  function init() {
    buildApp();
    setupConnectionListeners();
    const token = sessionStorage.getItem("alphaNationHQ.bridgeToken.v1");
    if (token && $("bridgeToken") && !$("bridgeToken").value) $("bridgeToken").value = token;
    const hash = location.hash.replace(/^#/, "");
    if (hash && $("page-" + hash)) showPage(hash);
    refreshAll();
    window.addEventListener("focus", refreshAll);
    window.addEventListener("alpha-hq-connection-state", refreshAll);
    window.setInterval(refreshAll, 30000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();