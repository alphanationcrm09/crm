// Alpha Nation AI HQ browser connector.
// Auth sessions persist only in this browser tab session and restore after refresh. Closing the tab ends the session; passwords are never stored.
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const SOURCES = {
  crm: {
    label: "CRM",
    url: "https://yzhtisfmlowkcvavgsxd.supabase.co",
    publishableKey: "sb_publishable_GIhI_6sDVvzggGR1nVvEBg_psCt4iQu",
    functionName: "ai-hq-crm-metrics",
    metrics: new Set(["policies", "draft_status", "commission_status", "retention_status"]),
  },
  website: {
    label: "Website",
    url: "https://fyndiedplgyiowqvkfsk.supabase.co",
    publishableKey: "sb_publishable_TK2l53Bvk9PHiJ1qcFnN5A_S6UesLH4",
    functionName: "ai-hq-website-metrics",
    metrics: new Set(["inquiries", "appointments", "agents"]),
  },
};

const sessions = new Map();
const $ = (id) => document.getElementById(id);

function publishConnectionState() {
  const connected = Object.fromEntries([...sessions.keys()].map((key) => [key, true]));
  window.dispatchEvent(new CustomEvent("alpha-hq-connection-state", { detail: { connected } }));
}

function setStatus(source, message, kind = "muted") {
  const node = $("status-" + source);
  if (!node) return;
  node.textContent = message;
  node.dataset.kind = kind;
  const pageNode = $("page-status-" + source);
  if (pageNode) { pageNode.textContent = message; pageNode.dataset.kind = kind; }
}

function validatePayload(source, payload) {
  if (!payload || payload.source !== source || !Array.isArray(payload.metrics)) {
    throw new Error("The connector returned an invalid response.");
  }
  if (payload.record_level_data_included !== false ||
      payload.customer_level_data_included !== false ||
      payload.automated_actions_executed !== 0) {
    throw new Error("The response did not satisfy the aggregate-only safety contract.");
  }
  if (payload.metrics.length > 100) throw new Error("The response exceeded the row limit.");
  for (const row of payload.metrics) {
    if (!row || Object.keys(row).sort().join(",") !== "category,metric,total" ||
        !SOURCES[source].metrics.has(row.metric) ||
        typeof row.category !== "string" || row.category.length > 80 ||
        !Number.isSafeInteger(row.total) || row.total < 0) {
      throw new Error("The response contained data outside the approved aggregate contract.");
    }
  }
  return payload;
}

function renderMetrics(source, payload) {
  const target = $("metrics-" + source + "-page") || $("metrics-" + source);
  target.replaceChildren();
  if (source === "crm" && payload.financial_metrics_restricted === true) {
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = "Commission and retention totals are restricted to CRM owners and admins.";
    target.append(note);
  }
  if (!payload.metrics.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No visible records were returned for the approved status groups.";
    target.append(empty);
  } else {
    const groups = new Map();
    for (const row of payload.metrics) {
      if (!groups.has(row.metric)) groups.set(row.metric, []);
      groups.get(row.metric).push(row);
    }
    for (const [metric, rows] of groups) {
      const heading = document.createElement("h3");
      heading.textContent = metric.replaceAll("_", " ");
      target.append(heading);
      const table = document.createElement("table");
      table.className = "metrics-table";
      const tbody = document.createElement("tbody");
      for (const row of rows) {
        const tr = document.createElement("tr");
        const category = document.createElement("td");
        const total = document.createElement("td");
        category.textContent = row.category;
        total.textContent = String(row.total);
        total.className = "metric-total";
        tr.append(category, total);
        tbody.append(tr);
      }
      table.append(tbody);
      target.append(table);
    }
  }
  const generated = $("generated-" + source + "-page") || $("generated-" + source);
  if (generated) generated.textContent = "Updated " + new Date(payload.generated_at).toLocaleString();
}

async function connect(source) {
  const config = SOURCES[source];
  const url = config.url;
  const anonKey = config.publishableKey;
  const email = $("email-" + source).value.trim();
  const password = $("password-" + source).value;
  const totp = $("totp-" + source)?.value.trim() || "";

  if (!url.startsWith("https://") || !anonKey || !email || !password) {
    setStatus(source, "Enter the authorized staff email and password.", "error");
    return;
  }

  setStatus(source, "Signing in securely…");
  $("connect-" + source).disabled = true;
  try {
    const client = createClient(url, anonKey, {
      auth: { persistSession: true, storage: window.sessionStorage, autoRefreshToken: true, detectSessionInUrl: false },
    });
    const { data, error } = await client.auth.signInWithPassword({ email, password });
    if (error || !data.session) throw new Error(error?.message || "Sign-in did not create a session.");

    if (source === "website") {
      const { data: assurance, error: assuranceError } = await client.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assuranceError) throw assuranceError;
      if (assurance?.currentLevel !== "aal2") {
        const { data: factors, error: factorError } = await client.auth.mfa.listFactors();
        if (factorError) throw factorError;
        const verified = (factors?.totp || []).find((factor) => factor.status === "verified");
        if (!verified || !totp) {
          throw new Error("Website access requires MFA. Enter the current 6-digit authenticator code and connect again.");
        }
        const { error: verifyError } = await client.auth.mfa.challengeAndVerify({
          factorId: verified.id,
          code: totp,
        });
        if (verifyError) throw verifyError;
      }
    }

    $("password-" + source).value = "";
    const totpInput = $("totp-" + source);
    if (totpInput) totpInput.value = "";
    setStatus(source, "Signed in. Loading approved aggregate metrics…", "ok");

    const { data: response, error: invokeError } = await client.functions.invoke(config.functionName, {
      method: "GET",
    });
    if (invokeError) throw new Error(invokeError.message || "Metrics endpoint unavailable.");
    const payload = validatePayload(source, response);
    renderMetrics(source, payload);
    sessions.set(source, client);
    publishConnectionState();
    setStatus(source, "Connected · aggregate metrics only", "ok");
  } catch (error) {
    sessions.delete(source);
    publishConnectionState();
    setStatus(source, error?.message || "Connection failed.", "error");
  } finally {
    $("connect-" + source).disabled = false;
  }
}

function disconnect(source) {
  const client = sessions.get(source);
  if (client) client.auth.signOut();
  sessions.delete(source);
  publishConnectionState();
  const metrics = $("metrics-" + source + "-page") || $("metrics-" + source);
  if (metrics) metrics.replaceChildren();
  const generated = $("generated-" + source + "-page") || $("generated-" + source);
  if (generated) generated.textContent = "";
  setStatus(source, "Disconnected · no session held", "muted");
}

async function restoreSession(source) {
  const config = SOURCES[source];
  const client = createClient(config.url, config.publishableKey, {
    auth: { persistSession: true, storage: window.sessionStorage, autoRefreshToken: true, detectSessionInUrl: false },
  });
  try {
    const { data, error } = await client.auth.getSession();
    if (error) throw error;
    if (!data.session) {
      setStatus(source, "Not connected · sign-in required", "muted");
      return;
    }
    if (source === "website") {
      const { data: assurance, error: assuranceError } = await client.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assuranceError) throw assuranceError;
      if (assurance?.currentLevel !== "aal2") {
        setStatus(source, "Session restored · MFA verification required; reconnect to continue", "error");
        return;
      }
    }
    setStatus(source, "Restored session. Refreshing approved metrics…", "ok");
    const { data: response, error: invokeError } = await client.functions.invoke(config.functionName, { method: "GET" });
    if (invokeError) throw new Error(invokeError.message || "Metrics endpoint unavailable.");
    renderMetrics(source, validatePayload(source, response));
    sessions.set(source, client);
    publishConnectionState();
    setStatus(source, "Connected · aggregate metrics only", "ok");
  } catch (error) {
    sessions.delete(source);
    publishConnectionState();
    setStatus(source, error?.message || "Could not restore session. Reconnect required.", "error");
  }
}

for (const source of Object.keys(SOURCES)) {
  $("url-" + source).value = SOURCES[source].url;
  $("connect-" + source).addEventListener("click", () => connect(source));
  $("disconnect-" + source).addEventListener("click", () => disconnect(source));
}
publishConnectionState();
Promise.all(Object.keys(SOURCES).map(restoreSession));
