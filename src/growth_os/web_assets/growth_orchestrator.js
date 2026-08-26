"use strict";
const STORAGE_KEY = "growth-os-onboarding-context";
const form = document.getElementById("controls");
const queue = document.getElementById("queue");
const statusBox = document.getElementById("status");
function text(tag, value) { const element = document.createElement(tag); element.textContent = value; return element; }
function savedContext() { try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); } catch (_error) { return null; } }
function friendlyDomain(domain) { return {website: "Website & SEO", geo: "GEO / AEO", social: "Social", authority: "Authority"}[domain] || domain; }
async function runCycle() {
  queue.replaceChildren();
  const tenant = document.getElementById("tenant").value.trim();
  const workspace = document.getElementById("workspace").value.trim();
  if (!tenant || !workspace) {
    statusBox.textContent = "Complete business setup first so Growth OS knows which workspace to review.";
    queue.append(text("li", "No workspace is selected."));
    return;
  }
  const button = form.querySelector("button");
  button.disabled = true;
  statusBox.textContent = "Reviewing saved evidence and updating priorities…";
  try {
    const response = await fetch(`/api/v1/tenants/${tenant}/workspaces/${workspace}/monitoring-cycles`, {method: "POST", headers: {"X-Tenant-ID": tenant}});
    if (!response.ok) throw new Error();
    const body = await response.json();
    const recommendations = body.recommendations || [];
    statusBox.textContent = body.deduplicated ? "The current evidence was already reviewed. Showing the existing priorities." : body.summary;
    if (!recommendations.length) queue.append(text("li", "No justified growth action was found in the available local evidence."));
    for (const recommendation of recommendations) {
      const item = text("li", `${recommendation.title}. ${friendlyDomain(recommendation.domain)}. ${recommendation.requires_approval ? "Approval required before action." : "Review when ready."}`);
      queue.append(item);
    }
  } catch (_error) {
    statusBox.textContent = "Growth priorities could not be refreshed. Check your saved setup and try again.";
    queue.append(text("li", "No priorities are available right now."));
  } finally { button.disabled = false; }
}
form.addEventListener("submit", event => { event.preventDefault(); runCycle(); });
const context = savedContext();
if (context?.tenantId && context?.workspaceId) {
  document.getElementById("tenant").value = context.tenantId;
  document.getElementById("workspace").value = context.workspaceId;
  runCycle();
} else {
  statusBox.textContent = "Complete business setup first so Growth OS knows which workspace to review.";
}
