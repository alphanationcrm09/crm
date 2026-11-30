(function(){
  "use strict";
  const $ = (id) => document.getElementById(id);
  const container = $("hq-pages");
  const shell = document.querySelector(".shell");
  const header = document.querySelector(".top");
  const nav = document.querySelector(".navbar");
  const footer = document.querySelector(".footer");
  if (!container || !shell || !header || !nav) return;

  const originalPages = {};
  [...container.querySelectorAll(".hq-page")].forEach((node) => {
    const key = node.id.replace(/^page-/, "");
    originalPages[key] = node;
  });
  const brand = header.querySelector(".brand");
  const ownerPill = header.querySelector(".pill");
  const clearButton = $("clearTasks");
  const legacy = document.createElement("div");
  legacy.className = "hq-runtime-anchor";
  legacy.setAttribute("aria-hidden", "true");
  if ($("today")) legacy.append($("today"));
  const hero = document.querySelector(".hero");
  const stats = document.querySelector(".stats");
  const mainGrid = document.querySelector(".grid.main");
  if (hero) legacy.append(hero);
  if (stats) legacy.append(stats);
  if (mainGrid) legacy.append(mainGrid);
  if (clearButton) legacy.append(clearButton);
  shell.append(legacy);

  const styleLink = document.createElement("link");
  styleLink.rel = "stylesheet";
  styleLink.href = "./hq-shell.css";
  document.head.append(styleLink);

  const layout = document.createElement("div");
  layout.className = "hq-layout";
  const sidebar = document.createElement("aside");
  sidebar.className = "hq-sidebar";
  const content = document.createElement("main");
  content.className = "hq-main";
  const topbar = document.createElement("div");
  topbar.className = "hq-topbar";
  const crumb = document.createElement("div");
  crumb.className = "hq-breadcrumb";
  crumb.textContent = "ALPHA NATION / PRIVATE OWNER WORKSPACE";
  const privateLabel = document.createElement("div");
  privateLabel.className = "hq-owner-pill";
  privateLabel.textContent = ownerPill ? ownerPill.textContent.trim() : "OWNER ACCESS";
  topbar.append(crumb, privateLabel);
  if (brand) sidebar.append(brand);
  const navData = [
    ["dashboard","Overview","◫","COMMAND"],
    ["departments","Departments","⌘","COMMAND"],
    ["activity","Activity log","≋","COMMAND"],
    ["tasks","Tasks","☷","COMMAND"],
    ["reports","Reports","▥","INTELLIGENCE"],
    ["connections","Connections","⇄","INFRASTRUCTURE"],
    ["local-ai","Local AI","◉","INFRASTRUCTURE"]
  ];
  const navGroups = document.createElement("div");
  let currentGroup = "";
  let currentNav = null;
  navData.forEach(([key,label,symbol,group]) => {
    if (group !== currentGroup) {
      const kicker = document.createElement("div");
      kicker.className = "hq-sidebar-kicker";
      kicker.textContent = group;
      navGroups.append(kicker);
      currentGroup = group;
    }
    if (!currentNav) {
      currentNav = document.createElement("div");
      currentNav.className = "hq-sidebar-nav";
      navGroups.append(currentNav);
    } else if (group !== currentGroup) {
      currentNav = document.createElement("div");
      currentNav.className = "hq-sidebar-nav";
      navGroups.append(currentNav);
    }
    const button = document.createElement("button");
    button.type = "button";
    button.className = "hq-nav-button";
    button.dataset.page = key;
    button.innerHTML = '<span class="hq-nav-symbol" aria-hidden="true"></span><span></span>';
    button.children[0].textContent = symbol;
    button.children[1].textContent = label;
    currentNav.append(button);
  });
  sidebar.append(navGroups);
  const bottom = document.createElement("div");
  bottom.className = "hq-sidebar-bottom";
  bottom.innerHTML = "<strong>ALPHA WOLF / OWNER</strong>Private operations environment";
  sidebar.append(bottom);

  const pageIds = ["dashboard","departments","activity","tasks","reports","connections","local-ai","crm","website"];
  const pages = {};
  pageIds.forEach((key) => {
    pages[key] = originalPages[key] || document.createElement("section");
    if (!pages[key].id) pages[key].id = "page-" + key;
    pages[key].classList.add("hq-page");
    pages[key].classList.remove("active");
  });
  const deptData = [
    {id:"ceo",name:"CEO",num:"01",symbol:"♜",summary:"Company priorities and cross-department coordination.",purpose:"Sets customer-acquisition priorities, sequences work, reviews evidence and reports decisions to the owner.",work:["Set weekly customer-acquisition priorities","Coordinate the seven specialist roles","Review verified work and exceptions","Maintain the owner decision register"]},
    {id:"marketing",name:"Marketing & Growth",num:"02",symbol:"↗",summary:"Technical SEO, content and organic discoverability.",purpose:"Improves Alpha Nation's organic discovery across Google and AI search, creates useful campaign education and manages approved organic distribution.",work:["Audit indexing, metadata and site structure","Research campaign search intent","Prepare useful educational articles","Manage approved organic social content","Track search and content performance"]},
    {id:"acquisition",name:"Sales & Acquisition",num:"03",symbol:"◎",summary:"Consumer qualification and licensed-agent handoff.",purpose:"Defines campaign-specific lead qualification, validates inquiry completeness and prepares qualified customer handoff to appropriately licensed agents.",work:["Maintain campaign qualification rules","Check inquiry completeness and duplicates","Route by product and supported state","Track lead quality and agent outcomes"]},
    {id:"operations",name:"Operations",num:"04",symbol:"▦",summary:"Lead processing, routing and workflow reliability.",purpose:"Monitors the customer journey from website inquiry through CRM delivery and agent follow-up.",work:["Monitor lead delivery and retries","Track workflow failures and recovery","Review response and follow-up queues","Reconcile website and CRM records"]},
    {id:"finance",name:"Finance",num:"05",symbol:"＄",summary:"Operating costs and customer-acquisition economics.",purpose:"Tracks approved operating costs and campaign economics from verified data; does not invent returns or authorize spending.",work:["Track actual tool and operating costs","Measure cost per qualified lead","Review campaign-level unit economics","Flag missing or inconsistent figures"]},
    {id:"technology",name:"Technology",num:"06",symbol:"⌘",summary:"Website, CRM, integrations and system health.",purpose:"Maintains the customer-facing website, secure CRM integration, AI runtime, automation scheduling and system recovery.",work:["Maintain secure website-to-CRM APIs","Test lead submission and deduplication","Monitor local AI and integrations","Manage previews, deployments and rollback"]},
    {id:"customer_care",name:"Customer Care",num:"07",symbol:"✉",summary:"Website questions, inquiries and human handoff.",purpose:"Answers routine website questions using approved information and routes requests requiring a licensed professional to the correct human team.",work:["Maintain campaign-specific approved answers","Triage visitor questions and complaints","Escalate regulated or personal advice","Track unresolved inquiries and handoffs"]},
    {id:"compliance",name:"Compliance & QA",num:"08",symbol:"✓",summary:"Consent, advertising claims and quality review.",purpose:"Reviews consent capture, campaign claims, licensing boundaries, privacy practices and quality controls across customer acquisition.",work:["Review consent and disclosure language","Check state and product restrictions","Review insurance and financial claims","Audit logs and customer-data handling"]}
  ];
  function heading(kicker,title,subtitle,right=""){
    const node=document.createElement("header");
    node.className="hq-page-heading";
    const left=document.createElement("div");
    left.innerHTML='<div class="hq-page-kicker"></div><h1 class="hq-page-title"></h1><p class="hq-page-subtitle"></p>';
    left.children[0].textContent=kicker;
    left.children[1].textContent=title;
    left.children[2].textContent=subtitle;
    node.append(left);
    if(right){const r=document.createElement("div");r.className="hq-date";r.textContent=right;node.append(r);}
    return node;
  }
  function sectionTitle(title,meta){
    const node=document.createElement("div");node.className="hq-section-heading";
    const h=document.createElement("h2");h.textContent=title;node.append(h);
    if(meta){const s=document.createElement("span");s.textContent=meta;node.append(s);}
    return node;
  }
  function empty(title,copy){
    const node=document.createElement("div");node.className="hq-empty-state";
    const strong=document.createElement("strong");strong.textContent=title;
    const p=document.createElement("div");p.textContent=copy;node.append(strong,p);return node;
  }
  function metric(label,value,note){
    const node=document.createElement("div");node.className="hq-metric";
    node.innerHTML='<div class="hq-metric-value"></div><div class="hq-metric-label"></div><div class="hq-metric-note"></div>';
    node.children[0].textContent=value;node.children[1].textContent=label;node.children[2].textContent=note;return node;
  }
  function getRoleStatus(id){
    const source=document.querySelector('[data-agent-status="'+id+'"]');
    return source ? source.textContent.trim() : "Availability not verified";
  }
  function openPage(key){
    Object.entries(pages).forEach(([name,node])=>node.classList.toggle("active",name===key));
    sidebar.querySelectorAll(".hq-nav-button").forEach(btn=>{
      if(btn.dataset.page===key)btn.setAttribute("aria-current","page");
      else btn.removeAttribute("aria-current");
    });
    crumb.textContent="ALPHA NATION / "+(key==="dashboard"?"OVERVIEW":key.replaceAll("-"," ").toUpperCase());
    history.replaceState(null,"","#"+key);
    window.scrollTo({top:0,behavior:"smooth"});
  }
  function createDepartmentPage(dept){
    const page=document.createElement("section");page.id="page-dept-"+dept.id;page.className="hq-page";
    page.append(heading("DEPARTMENT WORKSPACE",dept.name,dept.purpose));
    const status=document.createElement("div");status.className="hq-status-strip";
    const dot=document.createElement("span");dot.className="hq-status-dot";
    const stat=document.createElement("span");stat.textContent=getRoleStatus(dept.id);
    status.append(dot,stat);page.append(status);
    const grid=document.createElement("div");grid.className="hq-department-detail";
    const main=document.createElement("div");main.className="hq-detail-main";
    main.append(sectionTitle("Department responsibilities","DEFINED SCOPE"));
    const list=document.createElement("div");list.className="hq-responsibility-list";
    dept.work.forEach(item=>{const row=document.createElement("div");row.className="hq-responsibility";row.textContent=item;list.append(row);});
    main.append(list);
    const side=document.createElement("aside");side.className="hq-detail-side";
    side.append(sectionTitle("Work status","VERIFIED ACTIVITY"));
    side.append(empty("No execution records yet","This department is currently registered as a role. Tasks will appear here only after the execution engine, persistent task storage and audit log are connected. A planning response is not counted as completed work."));
    side.append(sectionTitle("Controls","OWNER REVIEW"));
    side.append(empty("Approval gates remain enabled","Publishing, customer contact, regulated claims, CRM writes and production deployments must use their assigned authorization and review controls."));
    grid.append(main,side);page.append(grid);pages["dept-"+dept.id]=page;container.append(page);
  }
  function buildOverview(){
    const page=pages.dashboard;page.replaceChildren();
    const dateText=new Date().toLocaleDateString(undefined,{weekday:"long",year:"numeric",month:"long",day:"numeric"});
    page.append(heading("OWNER COMMAND CENTRE","Hey Khanum, welcome!","Your company at a glance. Verified system state, department readiness and the day's recorded work.",dateText));
    const metrics=document.createElement("div");metrics.className="hq-metrics";metrics.id="hqMetrics";
    metrics.append(metric("Departments","08","Eight defined workspaces"));
    metrics.append(metric("AI roles ready",$("aiRoleCount")?.textContent.trim()||"0 / 8","Planning availability · not autonomous execution"));
    metrics.append(metric("Connections","0 / 2","CRM and website sessions"));
    metrics.append(metric("Today's tasks","—","No persistent task registry yet"));
    page.append(metrics);
    const layout=document.createElement("div");layout.className="hq-dashboard-grid";
    const left=document.createElement("section");
    left.append(sectionTitle("Department directory","08 WORKSPACES"));
    const grid=document.createElement("div");grid.className="hq-dept-grid";
    deptData.forEach(dept=>{
      const card=document.createElement("article");card.className="hq-dept-card";card.tabIndex=0;card.setAttribute("role","button");
      card.innerHTML='<div class="hq-dept-number"></div><div class="hq-dept-info"><div class="hq-dept-title"></div><div class="hq-dept-summary"></div><div class="hq-dept-status"></div></div><div class="hq-dept-arrow" aria-hidden="true">↗</div>';
      card.querySelector(".hq-dept-number").textContent=dept.num;
      card.querySelector(".hq-dept-title").textContent=dept.name;
      card.querySelector(".hq-dept-summary").textContent=dept.summary;
      card.querySelector(".hq-dept-status").textContent=getRoleStatus(dept.id);
      const go=()=>openPage("dept-"+dept.id);card.addEventListener("click",go);card.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();go();}});
      grid.append(card);
    });
    left.append(grid);
    const side=document.createElement("aside");side.className="hq-side-stack";
    const work=document.createElement("section");work.className="hq-side-panel";
    work.append(sectionTitle("Today's work","ACTUAL TASK RECORDS"));
    work.append(empty("Task execution is not connected","The current local runtime prepares plans only. No task is counted as running or completed until the persistent execution service is installed and produces an audited event."));
    const activity=document.createElement("section");activity.className="hq-side-panel";
    activity.append(sectionTitle("Latest AI activity","VERIFIED EVENTS"));
    activity.append(empty("No verified activity recorded","This feed will display the exact department, task, result, time and any error after the activity registry is connected."));
    const attention=document.createElement("section");attention.className="hq-side-panel";
    attention.append(sectionTitle("Owner attention","REVIEW QUEUE"));
    attention.append(empty("No review queue connected","Approval requests and integration failures will appear here when the workflow and audit services are enabled."));
    side.append(work,activity,attention);
    layout.append(left,side);page.append(layout);
  }
  function buildDepartments(){
    const page=pages.departments;page.replaceChildren();
    page.append(heading("COMPANY STRUCTURE","Departments","Open a dedicated workspace for each department. Each role has a defined responsibility and its own activity and approval view."));
    const grid=document.createElement("div");grid.className="hq-dept-grid";
    deptData.forEach(dept=>{
      const card=document.createElement("article");card.className="hq-dept-card";card.tabIndex=0;card.setAttribute("role","button");
      card.innerHTML='<div class="hq-dept-number"></div><div class="hq-dept-info"><div class="hq-dept-title"></div><div class="hq-dept-summary"></div><div class="hq-dept-status"></div></div><div class="hq-dept-arrow" aria-hidden="true">↗</div>';
      card.querySelector(".hq-dept-number").textContent=dept.num;card.querySelector(".hq-dept-title").textContent=dept.name;
      card.querySelector(".hq-dept-summary").textContent=dept.purpose;card.querySelector(".hq-dept-status").textContent=getRoleStatus(dept.id);
      const go=()=>openPage("dept-"+dept.id);card.addEventListener("click",go);card.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();go();}});
      grid.append(card);
    });
    page.append(grid);
  }
  function buildActivity(){
    const page=pages.activity;page.replaceChildren();
    page.append(heading("AUDIT TRAIL","Activity log","A chronological record of what each agent actually executed, what it produced and where it failed."));
    page.append(empty("Execution audit service not connected","The current browser task list is not a company-wide audit log. This page will remain empty until persistent task events are stored with timestamps, agent IDs, inputs, outputs and failure details."));
  }
  function buildTasks(){
    const page=pages.tasks;page.replaceChildren();
    page.append(heading("WORK MANAGEMENT","Tasks","Scheduled work, assigned department, execution state, deliverables and recovery history."));
    page.append(empty("Persistent task engine not connected","The existing task planner is local to this browser and creates plans only. Automatic task creation, scheduling, retries and completion tracking are not enabled yet."));
    page.append(empty("No demo tasks are displayed","Only tasks created by the real task service will appear here. No sample counts or simulated completion statuses are used."));
  }
  function buildReports(){
    const page=pages.reports;page.replaceChildren();
    page.append(heading("GROWTH INTELLIGENCE","Reports","Measure discovery, visitor engagement, qualified leads, CRM delivery and licensed-agent outcomes."));
    const row=document.createElement("div");row.className="hq-metrics";
    row.append(metric("Monthly qualified lead goal","100","Owner target · not a forecast"));
    row.append(metric("Agent conversion goal","30–40%","Owner target · measure from verified outcomes"));
    row.append(metric("Search visibility","—","Google Search Console not connected"));
    row.append(metric("Organic attribution","—","Analytics baseline not connected"));
    page.append(row);
    page.append(empty("No verified performance data connected","The CRM and website AI HQ connectors currently return aggregate policy and inquiry/appointment statuses only. They do not yet provide campaign attribution, qualified lead counts or agent conversion outcomes."));
  }
  function buildConnections(){
    const page=pages.connections;
    const top=document.createElement("div");top.className="hq-page-heading";
    top.append(heading("INFRASTRUCTURE","Connections","Manage the authenticated, read-only business-data sessions and access the dedicated CRM and website reports."));
    const shortcut=document.createElement("div");shortcut.style.cssText="display:flex;gap:8px;flex-wrap:wrap;margin:0 0 18px";
    [["crm","Open CRM metrics"],["website","Open Website metrics"]].forEach(([key,label])=>{
      const b=document.createElement("button");b.type="button";b.className="hq-link-button";b.textContent=label;b.addEventListener("click",()=>openPage(key));shortcut.append(b);
    });
    page.prepend(shortcut);
  }
  buildOverview();
  buildDepartments();
  buildActivity();
  buildTasks();
  buildReports();
  deptData.forEach(createDepartmentPage);
  buildConnections();

  container.replaceChildren(...pageIds.map(key=>pages[key]).filter(Boolean));
  const legacyTop=document.createElement("div");legacyTop.className="hq-hidden-control";
  if(clearButton)legacyTop.append(clearButton);
  content.append(topbar,container);
  if(footer)content.append(footer);
  layout.append(sidebar,content);
  shell.replaceChildren(layout,legacy);

  nav.replaceChildren();
  nav.classList.add("hq-sidebar-nav");
  const buttons=sidebar.querySelectorAll(".hq-nav-button");
  buttons.forEach(button=>button.addEventListener("click",()=>openPage(button.dataset.page)));
  const allPages=()=>Object.values(pages);
  function show(key){
    if(!pages[key] && !pages["dept-"+key])return;
    allPages().forEach(node=>node.classList.toggle("active",node.id==="page-"+key));
    Object.entries(pages).forEach(([name,node])=>node.classList.toggle("active",name===key));
    buttons.forEach(btn=>{if(btn.dataset.page===key)btn.setAttribute("aria-current","page");else btn.removeAttribute("aria-current");});
    crumb.textContent="ALPHA NATION / "+(key==="dashboard"?"OVERVIEW":key.replaceAll("-"," ").toUpperCase());
    history.replaceState(null,"","#"+key);
    window.scrollTo({top:0,behavior:"smooth"});
  }
  window.alphaHQShowPage=show;
  const initial=location.hash.slice(1);
  show(pages[initial]?initial:"dashboard");
  window.addEventListener("popstate",()=>{const key=location.hash.slice(1);show(pages[key]?key:"dashboard");});

  const connectionMetric=$("hqMetrics")?.children?.[2]?.querySelector(".hq-metric-value");
  function updateConnections(detail){
    const value=Object.values(detail?.connected||{}).filter(Boolean).length;
    if(connectionMetric)connectionMetric.textContent=value+" / 2";
  }
  window.addEventListener("alpha-hq-connection-state",event=>updateConnections(event.detail));
  const roleMetric=$("hqMetrics")?.children?.[1]?.querySelector(".hq-metric-value");
  if(roleMetric && $("aiRoleCount")){
    const observer=new MutationObserver(()=>{roleMetric.textContent=$("aiRoleCount").textContent.trim();});
    observer.observe($("aiRoleCount"),{childList:true,subtree:true,characterData:true});
  }
  window.addEventListener("alpha-hq-connection-state",event=>updateConnections(event.detail));
  document.querySelectorAll('[data-agent-status]').forEach(node=>{
    const dept=deptData.find(item=>item.id===node.dataset.agentStatus);
    if(dept) node.textContent=getRoleStatus(dept.id);
  });
})();