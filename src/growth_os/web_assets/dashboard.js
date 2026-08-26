"use strict";
const STORAGE_KEY = "growth-os-onboarding-context";
const $ = id => document.getElementById(id);
const app = $("app");

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}
function badge(state) {
  return el("span", state || "unknown", `badge ${state || "unavailable"}`);
}
function card(title, wide = false) {
  const node = el("article", undefined, `card${wide ? " wide" : ""}`);
  node.append(el("h2", title));
  return node;
}
function metricRow(metric) {
  const row = el("div", undefined, "metric");
  const left = el("div");
  left.append(
    el("strong", metric.label || metric.title || "Item"),
    el("div", metric.explanation || metric.body || "", "small"),
  );
  const right = el("div");
  right.append(el("div", metric.value ?? "Unknown"), badge(metric.state));
  row.append(left, right);
  return row;
}
function list(items, emptyMessage = "Nothing to review yet.") {
  if (!items?.length) return el("p", emptyMessage, "small");
  const root = el("ul");
  items.forEach(item => {
    const row = el("li");
    row.append(
      el("strong", item.title || item.label || "Item"),
      document.createTextNode(` ${item.body || item.value || ""} `),
      badge(item.state),
    );
    root.append(row);
  });
  return root;
}
function render(data) {
  app.replaceChildren();
  $("setup-needed").hidden = true;
  $("status").textContent = data.summary.plain_language_status;
  const summary = card("Current status", true);
  summary.append(el("p", data.summary.customer), el("p", data.truth_policy, "small"));
  app.append(summary);
  const metrics = card("Metrics with evidence");
  data.metrics.forEach(metric => metrics.append(metricRow(metric)));
  app.append(metrics);
  const memory = card("Business memory");
  Object.values(data.business_memory).forEach(item => memory.append(metricRow(item)));
  app.append(memory);
  const priorities = card("Recommended priorities", true);
  priorities.append(list(data.priorities, "Run a monitoring cycle to create evidence-backed priorities."));
  app.append(priorities);
  const assets = card("Connected assets");
  assets.append(
    el("h3", "Websites"),
    list(data.customer_assets.sites, "No website has been added."),
    el("h3", "External connectors"),
    list(data.customer_assets.connectors, "No external connectors are configured."),
  );
  app.append(assets);
  const findings = card("Latest findings");
  Object.entries(data.findings).forEach(([name, items]) => {
    findings.append(el("h3", name.replaceAll("_", " / ")), list(items));
  });
  app.append(findings);
  const monitoring = card("Work status");
  monitoring.append(
    metricRow(data.monitoring.status),
    el("h3", "Changes"), list(data.monitoring.changes),
    el("h3", "Completed"), list(data.monitoring.completed_work),
    el("h3", "Blocked"), list(data.monitoring.blocked_work),
  );
  app.append(monitoring);
  const approvals = card("Approvals and proposals");
  approvals.append(list(data.approvals, "No approvals are waiting."));
  app.append(approvals);
  const audit = card("Report evidence", true);
  audit.append(
    list(data.audit_history, "No audit events are available yet."),
    el("p", `Evidence references: ${data.provenance.evidence_count}`, "small"),
  );
  app.append(audit);
}
function savedContext() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); }
  catch (_error) { return null; }
}
async function load(method = "GET") {
  const tenant = $("tenant").value.trim();
  const workspace = $("workspace").value.trim();
  if (!tenant || !workspace) {
    $("status").textContent = "Complete business setup to open your dashboard.";
    $("setup-needed").hidden = false;
    return;
  }
  const button = method === "POST" ? $("report") : $("load");
  button.disabled = true;
  $("status").textContent = method === "POST" ? "Preparing today’s evidence-backed report…" : "Refreshing your workspace…";
  const path = method === "POST"
    ? `/api/v1/tenants/${tenant}/workspaces/${workspace}/reports`
    : `/api/v1/tenants/${tenant}/workspaces/${workspace}/dashboard`;
  try {
    const response = await fetch(path, {method, headers: {"X-Tenant-ID": tenant}});
    if (!response.ok) throw new Error();
    const data = await response.json();
    render(data.report || data);
    if (data.deduplicated !== undefined) {
      $("status").textContent = data.deduplicated
        ? "Today’s existing report is ready. No duplicate was created."
        : "Today’s report was generated and saved.";
    }
  } catch (_error) {
    app.replaceChildren();
    $("status").textContent = "We could not load this workspace. Return to business setup or try again.";
    $("setup-needed").hidden = false;
  } finally {
    button.disabled = false;
  }
}

$("load").addEventListener("click", () => load("GET"));
$("report").addEventListener("click", () => load("POST"));
const context = savedContext();
if (context?.tenantId && context?.workspaceId) {
  $("tenant").value = context.tenantId;
  $("workspace").value = context.workspaceId;
  load();
} else {
  $("status").textContent = "Complete business setup to open your dashboard.";
  $("setup-needed").hidden = false;
}
