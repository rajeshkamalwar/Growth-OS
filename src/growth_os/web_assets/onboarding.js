"use strict";

const STORAGE_KEY = "growth-os-onboarding-context";
const form = document.querySelector("#onboarding-form");
const loading = document.querySelector("#loading");
const notice = document.querySelector("#notice");
const errorBox = document.querySelector("#error");
const errorMessage = document.querySelector("#error-message");
const nextButton = document.querySelector("#next");
const backButton = document.querySelector("#back");
const analyzeButton = document.querySelector("#analyze");
let step = 0;
let retryAction = null;
let context = {tenantId:null,workspaceId:null,site:null,profile:null,goal:null,competitors:[],policy:null};
const goalSelect = document.querySelector("#objective");
const goalOptions = Array.from(goalSelect.options).map(option => ({value:option.value,label:option.textContent}));
const goalPrompts = {
  LEAD_GENERATION:"What number or quality of enquiries would show progress?",
  ONLINE_SALES:"What sales outcome would show progress?",
  QUALIFIED_TRAFFIC:"What qualified traffic outcome would show progress?",
  ORGANIC_SEARCH_VISIBILITY:"What organic search outcome would show progress?",
  LOCAL_SEARCH_VISIBILITY:"What local search outcome would show progress?",
  GEO_AI_VISIBILITY:"What AI visibility outcome would show progress?",
  CONVERSION_RATE:"What conversion outcome would show progress?",
  SOCIAL_GROWTH:"What audience growth outcome would show progress?",
  SOCIAL_ENGAGEMENT:"What engagement outcome would show progress?",
  AUTHORITY_BACKLINKS:"What authority outcome would show progress?",
  BRAND_AWARENESS:"How will you measure stronger awareness?",
  PRODUCT_LAUNCH:"What launch outcome would show progress?",
  MARKET_EXPANSION:"What market expansion outcome would show progress?",
  RETENTION:"What retention outcome would show progress?",
  OTHER:"How will you recognize success?"
};

const value = id => document.querySelector(`#${id}`).value.trim();
const nullable = id => value(id) || null;
const setValue = (id, newValue) => { document.querySelector(`#${id}`).value = newValue || ""; };
const path = (suffix = "") => `/api/v1/tenants/${context.tenantId}${suffix}`;
const requestHeaders = () => ({"Content-Type":"application/json","X-Tenant-ID":context.tenantId});

function showError(message, action = null) {
  errorMessage.textContent = message;
  errorBox.hidden = false;
  notice.hidden = true;
  retryAction = action;
}
function clearMessages() { errorBox.hidden = true; notice.hidden = true; retryAction = null; }
function saveNavigation() { localStorage.setItem(STORAGE_KEY, JSON.stringify({tenantId:context.tenantId,workspaceId:context.workspaceId,step})); }
async function api(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let message = "We could not save that. Check your details and try again.";
    try {
      const body = await response.json();
      if (body.error?.message) message = body.error.message;
      if (body.error?.code === "conflict") message = "That entry already exists. Reload your saved progress and try again.";
    } catch (_ignored) {}
    const failure = new Error(message);
    failure.status = response.status;
    throw failure;
  }
  return response.json();
}

function render() {
  document.querySelectorAll(".step").forEach((section, index) => { section.hidden = index !== step; });
  document.querySelector("#step-panel").setAttribute("aria-labelledby", `step-title-${step}`);
  document.querySelectorAll("#step-list li").forEach((item, index) => index === step ? item.setAttribute("aria-current", "step") : item.removeAttribute("aria-current"));
  document.querySelector("#progress-label").textContent = `Step ${step + 1} of 5`;
  document.querySelector("#progress-bar").style.width = `${(step + 1) * 20}%`;
  backButton.hidden = step === 0;
  nextButton.hidden = step === 0;
  nextButton.textContent = step === 4 ? "Complete setup" : "Save and continue";
  if (step === 4) renderReview();
  document.querySelector(`.step[data-step="${step}"] h2`).focus();
}
function setBusy(busy, label = "Saving…") {
  nextButton.disabled = busy;
  backButton.disabled = busy;
  analyzeButton.disabled = busy;
  if (busy) nextButton.textContent = label;
  else nextButton.textContent = step === 4 ? "Complete setup" : "Save and continue";
}
function reviewSection(title, text) {
  const section = document.createElement("section");
  const heading = document.createElement("h3");
  const body = document.createElement("p");
  heading.textContent = title;
  body.textContent = text || "Not added";
  section.append(heading, body);
  return section;
}
function autonomySummary() {
  const choice = document.querySelector("input[name=level]:checked").parentElement;
  const title = choice.querySelector("strong").textContent;
  const detail = choice.querySelector("span").textContent.slice(title.length);
  return `${title} — ${detail}`;
}
function positioningValue() {
  const category = value("industry-category");
  const positioning = value("positioning");
  return [category && `Industry/category: ${category}`, positioning && `Value proposition/positioning: ${positioning}`].filter(Boolean).join("\n") || null;
}
function goalLabel() { return goalSelect.selectedOptions[0]?.textContent || "Not selected"; }
function updateGoalFields() {
  const code = goalSelect.value;
  const customGoal = document.querySelector("#custom-goal");
  document.querySelector("#goal-follow-up").hidden = !code;
  document.querySelector("#custom-goal-group").hidden = code !== "OTHER";
  customGoal.required = code === "OTHER";
  document.querySelector("#success-definition-label").firstChild.textContent = `${goalPrompts[code] || "How will you recognize success?"} `;
}
function filterGoals() {
  const query = value("goal-search").toLowerCase();
  const selected = goalSelect.value;
  goalSelect.replaceChildren(...goalOptions.filter(option => !option.value || option.label.toLowerCase().includes(query) || option.value === selected).map(option => {
    const element = document.createElement("option");
    element.value = option.value;
    element.textContent = option.label;
    element.selected = option.value === selected;
    return element;
  }));
}
function persistedSuccessDefinition() {
  const success = nullable("success-definition");
  const custom = nullable("custom-goal");
  if (goalSelect.value !== "OTHER" || !custom) return success;
  return [`Custom goal: ${custom}`, success && `Success: ${success}`].filter(Boolean).join("\n");
}
function renderReview() {
  document.querySelector("#review").replaceChildren(
    reviewSection("Organization and workspace", `${value("tenant-name")} — ${value("workspace-name")}`),
    reviewSection("Website", `${value("site-name")} — ${value("confirmed-site-url")}`),
    reviewSection("Business", [value("company-name"), value("business-description"), value("products-services"), value("industry-category"), value("positioning"), value("target-audience"), value("locations-markets")].filter(Boolean).join("\n")),
    reviewSection("Primary goal", `${goalLabel()}${value("custom-goal") ? ` — ${value("custom-goal")}` : ""}`),
    reviewSection("Autonomy preference", autonomySummary())
  );
}

function evidenceType(item, fallback = "INFERRED") { return (item.evidence_type || fallback).toUpperCase(); }
function sourceUrl(item, result) { return item.source_url || result.final_url?.value || "Public website"; }
function evidenceItem(item, result, targetId, fallbackType = "INFERRED") {
  const card = document.createElement("article");
  card.className = "evidence-card";
  const valueText = document.createElement("p");
  valueText.className = "evidence-value";
  valueText.textContent = item.value;
  const meta = document.createElement("p");
  meta.className = "evidence-meta";
  const type = evidenceType(item, fallbackType);
  meta.textContent = `${type} · ${item.confidence || "low"} confidence · ${item.provenance || "public website"} · Source: ${sourceUrl(item, result)}`;
  const use = document.createElement("button");
  use.type = "button";
  use.className = "button text use-suggestion";
  use.textContent = "Use this suggestion";
  use.addEventListener("click", () => {
    const target = document.querySelector(`#${targetId}`);
    if (targetId === "products-services" && target.value.trim()) target.value = `${target.value.trim()}\n${item.value}`;
    else target.value = item.value;
    target.focus();
  });
  card.append(valueText, meta, use);
  return card;
}
function addEvidence(targetId, item, result, fallbackType) {
  if (!item?.value) return;
  document.querySelector(`#${targetId}-evidence`).append(evidenceItem(item, result, targetId, fallbackType));
}
function candidateValues(result, kinds) { return (result.business_context_candidates || []).filter(item => kinds.includes(item.kind)); }
function directCandidate(result, names) {
  for (const name of names) {
    const item = result[name];
    if (item?.value) return item;
    if (typeof item === "string" && item.trim()) return {value:item,provenance:`discovery ${name.replaceAll("_", " ")}`,confidence:"low",evidence_type:"INFERRED"};
  }
  return null;
}
function uniqueItems(items) {
  const seen = new Set();
  return items.filter(item => {
    const key = `${item.kind || ""}:${item.value || item.url || ""}`;
    if (!key.replace(":", "") || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
function addLinkRow(item = {}) {
  const container = document.querySelector("#discovered-links");
  const row = document.createElement("div");
  row.className = "link-row";
  const label = document.createElement("label");
  const inputId = `review-link-${container.children.length}`;
  label.htmlFor = inputId;
  label.textContent = item.kind === "social_profile" ? "Social profile" : item.kind === "contact_page" ? "Contact page" : "Important page";
  const input = document.createElement("input");
  input.id = inputId;
  input.type = "text";
  input.inputMode = "url";
  input.value = item.value || item.url || "";
  input.placeholder = "https://example.com/contact";
  const meta = document.createElement("p");
  meta.className = "evidence-meta";
  if (item.provenance || item.confidence || item.evidence_type) meta.textContent = `${evidenceType(item, "OBSERVED")} · ${item.confidence || "low"} confidence · ${item.provenance || "public link"} · Source: ${item.source_url || "Public website"}`;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "button text remove-link";
  remove.textContent = "Remove link";
  remove.addEventListener("click", () => row.remove());
  row.append(label, input, meta, remove);
  container.append(row);
}
function applyDiscovery(result) {
  document.querySelectorAll(".evidence-list").forEach(list => list.replaceChildren());
  document.querySelector("#discovered-links").replaceChildren();
  const finalUrl = result.final_url;
  setValue("site-url", finalUrl.value);
  setValue("confirmed-site-url", finalUrl.value);
  addEvidence("site-url", {...finalUrl,evidence_type:"OBSERVED",source_url:finalUrl.value}, result, "OBSERVED");

  const name = directCandidate(result, ["business_name_candidate", "business_name", "name"]) || candidateValues(result, ["business_name"])[0] || result.title;
  if (name) {
    setValue("company-name", name.value);
    setValue("tenant-name", name.value);
    setValue("workspace-name", `${name.value} Growth`);
    setValue("site-name", name.value);
    addEvidence("company-name", name, result, "INFERRED");
  } else setValue("site-name", "Main website");

  const descriptions = uniqueItems([...candidateValues(result, ["business_description", "description"]), directCandidate(result, ["business_description", "meta_description", "description"])].filter(Boolean));
  if (descriptions[0]) setValue("business-description", descriptions[0].value);
  descriptions.forEach(item => addEvidence("business-description", item, result, "OBSERVED"));

  const fieldMap = [
    ["products-services", ["offering", "product", "service", "products_services"], ["products_services", "offerings"]],
    ["industry-category", ["industry", "category", "industry_category"], ["industry_category", "industry", "category"]],
    ["positioning", ["value_proposition", "positioning"], ["value_proposition", "positioning"]],
    ["target-audience", ["target_audience", "audience"], ["target_audience", "audience"]],
    ["locations-markets", ["location", "locations_markets", "market"], ["locations_markets", "location", "locations"]]
  ];
  fieldMap.forEach(([targetId, kinds, directNames]) => {
    const direct = directCandidate(result, directNames);
    const items = uniqueItems([...candidateValues(result, kinds), ...(Array.isArray(result[directNames[0]]) ? result[directNames[0]] : []), direct].filter(Boolean));
    if (items.length) setValue(targetId, targetId === "products-services" ? items.map(item => item.value).join("\n") : items[0].value);
    items.forEach(item => addEvidence(targetId, item, result, "INFERRED"));
  });

  const contextLinks = candidateValues(result, ["contact_page", "social_profile", "important_page"]);
  const responseLinks = [...(result.public_social_links || []).map(item => ({...item,value:item.url,kind:"social_profile",evidence_type:"OBSERVED",source_url:finalUrl.value})), ...(result.important_same_origin_links || []).map(item => ({...item,value:item.url,kind:"important_page",evidence_type:"OBSERVED",source_url:finalUrl.value}))];
  uniqueItems([...contextLinks, ...responseLinks]).forEach(addLinkRow);

  const source = document.querySelector("#discovery-source");
  source.textContent = `Suggestions from ${finalUrl.value}. ${result.inspected_pages?.length || 1} public page${result.inspected_pages?.length === 1 ? " was" : "s were"} inspected. Review before saving.`;
  source.hidden = false;
}

async function analyze() {
  clearMessages();
  const input = document.querySelector("#site-url");
  if (!input.checkValidity()) { input.reportValidity(); input.focus(); return; }
  setBusy(true, "Analyzing…");
  analyzeButton.textContent = "Analyzing…";
  try {
    const result = await api("/api/v1/onboarding/discover", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({website_url:value("site-url")})});
    applyDiscovery(result);
    step = 1;
    render();
    notice.textContent = "Website suggestions are ready. Nothing has been saved yet.";
    notice.hidden = false;
  } catch (failure) {
    showError(failure.message, analyze);
  } finally {
    setBusy(false);
    analyzeButton.textContent = "Analyze my business";
  }
}

async function saveCurrentStep() {
  if (step === 1) {
    if (!context.tenantId) {
      const tenant = await api("/api/v1/tenants", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:value("tenant-name")})});
      context.tenantId = tenant.id;
    } else await api(path(), {method:"PATCH",headers:requestHeaders(),body:JSON.stringify({name:value("tenant-name")})});
    if (!context.workspaceId) {
      const workspace = await api(path("/workspaces"), {method:"POST",headers:requestHeaders(),body:JSON.stringify({name:value("workspace-name")})});
      context.workspaceId = workspace.id;
    } else await api(path(`/workspaces/${context.workspaceId}`), {method:"PATCH",headers:requestHeaders(),body:JSON.stringify({name:value("workspace-name")})});
    const sitePayload = {workspace_id:context.workspaceId,name:value("site-name"),url:value("confirmed-site-url")};
    context.site = await api(context.site ? path(`/sites/${context.site.id}`) : path("/sites"), {method:context.site ? "PATCH" : "POST",headers:requestHeaders(),body:JSON.stringify(context.site ? {name:sitePayload.name,url:sitePayload.url} : sitePayload)});
    const profilePayload = {company_name:value("company-name"),business_description:nullable("business-description"),products_services:nullable("products-services"),target_audience:nullable("target-audience"),locations_markets:nullable("locations-markets"),positioning:positioningValue(),brand_voice:context.profile?.brand_voice || null};
    context.profile = await api(path(`/workspaces/${context.workspaceId}/business-profile`), {method:context.profile ? "PATCH" : "POST",headers:requestHeaders(),body:JSON.stringify(profilePayload)});
    saveNavigation();
  } else if (step === 2) {
    const payload = {objective:value("objective"),success_definition:persistedSuccessDefinition(),target_date:nullable("target-date")};
    context.goal = await api(path(`/workspaces/${context.workspaceId}/primary-growth-goal`), {method:context.goal ? "PATCH" : "POST",headers:requestHeaders(),body:JSON.stringify(payload)});
  } else if (step === 3) {
    const payload = {level:document.querySelector("input[name=level]:checked").value,is_paused:true};
    context.policy = await api(path(`/workspaces/${context.workspaceId}/autonomy-policy`), {method:context.policy ? "PATCH" : "POST",headers:requestHeaders(),body:JSON.stringify(payload)});
  }
}
function populate(tenant, businessContext) {
  context.site = businessContext.sites[0] || null;
  context.profile = businessContext.business_profile;
  context.goal = businessContext.primary_goal;
  context.competitors = businessContext.competitors;
  context.policy = businessContext.autonomy_preference;
  setValue("tenant-name", tenant.name);
  setValue("workspace-name", businessContext.workspace.name);
  if (context.site) { setValue("site-name", context.site.name); setValue("site-url", context.site.url); setValue("confirmed-site-url", context.site.url); }
  if (context.profile) {
    setValue("company-name", context.profile.company_name);
    setValue("business-description", context.profile.business_description);
    setValue("products-services", context.profile.products_services);
    setValue("target-audience", context.profile.target_audience);
    setValue("locations-markets", context.profile.locations_markets);
    const stored = context.profile.positioning || "";
    const industry = stored.match(/^Industry\/category: (.*)$/m);
    const positioning = stored.match(/^Value proposition\/positioning: ([\s\S]*)$/m);
    setValue("industry-category", industry?.[1] || "");
    setValue("positioning", positioning?.[1] || (industry ? "" : stored));
  }
  if (context.goal) {
    const knownGoal = goalOptions.some(option => option.value === context.goal.objective);
    setValue("objective", knownGoal ? context.goal.objective : "OTHER");
    const storedSuccess = context.goal.success_definition || "";
    const customMatch = storedSuccess.match(/^Custom goal: (.*)$/m);
    const successMatch = storedSuccess.match(/^Success: ([\s\S]*)$/m);
    setValue("custom-goal", customMatch?.[1] || (knownGoal ? "" : context.goal.objective));
    setValue("success-definition", successMatch?.[1] || (customMatch ? "" : storedSuccess));
    setValue("target-date", context.goal.target_date);
    updateGoalFields();
  }
  if (context.policy) document.querySelector(`input[name=level][value="${context.policy.level}"]`).checked = true;
  if (!context.site || !context.profile) step = 1;
  else if (!context.goal) step = 2;
  else if (!context.policy) step = 3;
  else step = 4;
}
async function resume() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (saved?.tenantId) {
      context.tenantId = saved.tenantId;
      context.workspaceId = saved.workspaceId || null;
      const tenant = await api(path(), {headers:requestHeaders()});
      if (context.workspaceId) {
        const businessContext = await api(path(`/workspaces/${context.workspaceId}/business-context`), {headers:requestHeaders()});
        populate(tenant, businessContext);
        notice.textContent = "Saved progress restored. Review or update any step.";
      } else {
        setValue("tenant-name", tenant.name);
        step = 1;
        notice.textContent = "Your organization was saved. Continue setup.";
      }
      notice.hidden = false;
    }
  } catch (_failure) {
    localStorage.removeItem(STORAGE_KEY);
    context = {tenantId:null,workspaceId:null,site:null,profile:null,goal:null,competitors:[],policy:null};
    notice.textContent = "We could not restore that saved navigation. Start again; no business data was changed.";
    notice.hidden = false;
  }
  loading.hidden = true;
  form.hidden = false;
  render();
}

analyzeButton.addEventListener("click", analyze);
document.querySelector("#goal-search").addEventListener("input", filterGoals);
goalSelect.addEventListener("change", updateGoalFields);
document.querySelector("#add-link").addEventListener("click", () => addLinkRow());
document.querySelector("#no-website").addEventListener("click", () => {
  clearMessages();
  document.querySelector("#no-website-help").hidden = false;
  setValue("site-name", "Main website");
  setValue("confirmed-site-url", value("site-url"));
  step = 1;
  render();
});
form.addEventListener("submit", async event => {
  event.preventDefault();
  clearMessages();
  const section = document.querySelector(`.step[data-step="${step}"]`);
  const invalid = section.querySelector(":invalid");
  if (invalid) { invalid.reportValidity(); invalid.focus(); return; }
  setBusy(true);
  let completed = false;
  try {
    await saveCurrentStep();
    if (step < 4) { step += 1; saveNavigation(); render(); }
    else {
      completed = true;
      notice.textContent = "Setup complete and saved. Growth OS remains paused. Open your dashboard to review the workspace and choose what to do next.";
      notice.hidden = false;
    }
  } catch (failure) {
    showError(failure.message, () => form.requestSubmit());
  } finally {
    setBusy(false);
    if (completed) { nextButton.hidden = true; document.querySelector("#open-dashboard").hidden = false; }
  }
});
backButton.addEventListener("click", () => { if (step > 0) { clearMessages(); step -= 1; render(); } });
document.querySelector("#retry").addEventListener("click", async () => {
  const action = retryAction;
  clearMessages();
  if (action) await action();
  else if (step === 0) analyzeButton.focus();
  else nextButton.focus();
});
resume();
