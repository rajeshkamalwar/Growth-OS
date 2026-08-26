"use strict";
const STORAGE_KEY="growth-os-onboarding-context";
const form=document.querySelector("#onboarding-form");
const loading=document.querySelector("#loading");
const notice=document.querySelector("#notice");
const errorBox=document.querySelector("#error");
const errorMessage=document.querySelector("#error-message");
const nextButton=document.querySelector("#next");
const backButton=document.querySelector("#back");
let step=0;
let context={tenantId:null,workspaceId:null,site:null,profile:null,goal:null,competitors:[],policy:null};

function value(id){return document.querySelector(`#${id}`).value.trim()}
function nullable(id){const result=value(id);return result||null}
function setValue(id,newValue){document.querySelector(`#${id}`).value=newValue||""}
function path(suffix=""){return `/api/v1/tenants/${context.tenantId}${suffix}`}
function requestHeaders(){return {"Content-Type":"application/json","X-Tenant-ID":context.tenantId}}
function showError(message){errorMessage.textContent=message;errorBox.hidden=false;notice.hidden=true}
function clearMessages(){errorBox.hidden=true;notice.hidden=true}
function setBusy(busy){nextButton.disabled=busy;backButton.disabled=busy;nextButton.textContent=busy?"Saving…":step===7?"Complete setup":"Save and continue"}
function saveNavigation(){localStorage.setItem(STORAGE_KEY,JSON.stringify({tenantId:context.tenantId,workspaceId:context.workspaceId,step}))}

async function api(url,options={}){
  const response=await fetch(url,options);
  if(!response.ok){
    let message="We could not save that. Check your details and try again.";
    try{const body=await response.json();if(body.error?.code==="conflict")message="That entry already exists. Reload your saved progress and try again."}catch(_ignored){}
    const failure=new Error(message);failure.status=response.status;throw failure;
  }
  return response.json();
}

function render(){
  document.querySelectorAll(".step").forEach((section,index)=>section.hidden=index!==step);
  document.querySelector("#step-panel").setAttribute("aria-labelledby",`step-title-${step}`);
  document.querySelectorAll("#step-list li").forEach((item,index)=>index===step?item.setAttribute("aria-current","step"):item.removeAttribute("aria-current"));
  document.querySelector("#progress-label").textContent=`Step ${step+1} of 8`;
  document.querySelector("#progress-bar").style.width=`${(step+1)*12.5}%`;
  backButton.hidden=step===0;
  nextButton.textContent=step===7?"Complete setup":"Save and continue";
  if(step===7)renderReview();
  document.querySelector(`.step[data-step="${step}"] h2`).focus();
}

function reviewSection(title,text){
  const section=document.createElement("section"),heading=document.createElement("h3"),body=document.createElement("p");
  heading.textContent=title;body.textContent=text||"Not added";section.append(heading,body);return section;
}
function autonomySummary(){
  const choice=document.querySelector("input[name=level]:checked").parentElement;
  const title=choice.querySelector("strong").textContent;
  const detail=choice.querySelector("span").textContent.slice(title.length);
  return `${title} — ${detail}`;
}
function renderReview(){
  const review=document.querySelector("#review");review.replaceChildren(
    reviewSection("Organization and workspace",`${value("tenant-name")} — ${value("workspace-name")}`),
    reviewSection("Website",`${value("site-name")} — ${value("site-url")}`),
    reviewSection("Business",`${value("company-name")}\n${value("business-description")}\n${value("products-services")}`),
    reviewSection("Audience and markets",`${value("target-audience")}\n${value("locations-markets")}\n${value("positioning")}\n${value("brand-voice")}`),
    reviewSection("Primary goal",value("objective")),
    reviewSection("Competitors",value("competitors")),
    reviewSection("Autonomy preference",autonomySummary())
  );
}

async function saveCurrentStep(){
  if(step===0){
    if(!context.tenantId){
      const tenant=await api("/api/v1/tenants",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:value("tenant-name")})});
      context.tenantId=tenant.id;saveNavigation();
    }else{
      await api(path(""),{method:"PATCH",headers:requestHeaders(),body:JSON.stringify({name:value("tenant-name")})});
    }
    if(!context.workspaceId){
      const workspaces=await api(path("/workspaces?limit=100&offset=0"),{headers:requestHeaders()});
      const existing=workspaces.items.find(item=>item.name===value("workspace-name"));
      const workspace=existing||await api(path("/workspaces"),{method:"POST",headers:requestHeaders(),body:JSON.stringify({name:value("workspace-name")})});context.workspaceId=workspace.id;
    }else{
      await api(path(`/workspaces/${context.workspaceId}`),{method:"PATCH",headers:requestHeaders(),body:JSON.stringify({name:value("workspace-name")})});
    }
    saveNavigation();
  }else if(step===1){
    const payload={workspace_id:context.workspaceId,name:value("site-name"),url:value("site-url")};
    context.site=await api(context.site?path(`/sites/${context.site.id}`):path("/sites"),{method:context.site?"PATCH":"POST",headers:requestHeaders(),body:JSON.stringify(context.site?{name:payload.name,url:payload.url}:payload)});
  }else if(step===2||step===3){
    const payload={company_name:value("company-name"),business_description:nullable("business-description"),products_services:nullable("products-services"),target_audience:nullable("target-audience"),locations_markets:nullable("locations-markets"),positioning:nullable("positioning"),brand_voice:nullable("brand-voice")};
    context.profile=await api(path(`/workspaces/${context.workspaceId}/business-profile`),{method:context.profile?"PATCH":"POST",headers:requestHeaders(),body:JSON.stringify(payload)});
  }else if(step===4){
    const payload={objective:value("objective"),success_definition:nullable("success-definition"),target_date:nullable("target-date")};
    context.goal=await api(path(`/workspaces/${context.workspaceId}/primary-growth-goal`),{method:context.goal?"PATCH":"POST",headers:requestHeaders(),body:JSON.stringify(payload)});
  }else if(step===5){
    const names=value("competitors").split("\n").map(name=>name.trim()).filter(Boolean);
    if(names.length>20||names.some(name=>name.length>200))throw new Error("Add no more than 20 competitors, with each name under 200 characters.");
    if(new Set(names).size!==names.length)throw new Error("List each competitor only once.");
    const catalog=await api(path(`/workspaces/${context.workspaceId}/competitors?include_archived=true&limit=100&offset=0`),{headers:requestHeaders()});
    const byName=new Map(catalog.items.map(item=>[item.name,item]));
    const selected=[];
    for(const name of names){
      let existing=byName.get(name);
      if(existing?.is_archived)existing=await api(path(`/workspaces/${context.workspaceId}/competitors/${existing.id}`),{method:"PATCH",headers:requestHeaders(),body:JSON.stringify({is_archived:false})});
      if(!existing)existing=await api(path(`/workspaces/${context.workspaceId}/competitors`),{method:"POST",headers:requestHeaders(),body:JSON.stringify({name})});
      selected.push(existing);
    }
    const selectedNames=new Set(names);
    for(const existing of catalog.items){
      if(!existing.is_archived&&!selectedNames.has(existing.name))await api(path(`/workspaces/${context.workspaceId}/competitors/${existing.id}`),{method:"PATCH",headers:requestHeaders(),body:JSON.stringify({is_archived:true})});
    }
    context.competitors=selected;
  }else if(step===6){
    const payload={level:document.querySelector("input[name=level]:checked").value,is_paused:true};
    context.policy=await api(path(`/workspaces/${context.workspaceId}/autonomy-policy`),{method:context.policy?"PATCH":"POST",headers:requestHeaders(),body:JSON.stringify(payload)});
  }
}

function populate(tenant,businessContext){
  context.site=businessContext.sites[0]||null;context.profile=businessContext.business_profile;context.goal=businessContext.primary_goal;context.competitors=businessContext.competitors;context.policy=businessContext.autonomy_preference;
  setValue("tenant-name",tenant.name);setValue("workspace-name",businessContext.workspace.name);
  if(context.site){setValue("site-name",context.site.name);setValue("site-url",context.site.url)}
  if(context.profile){for(const field of ["company_name","business_description","products_services","target_audience","locations_markets","positioning","brand_voice"]){setValue(field.replaceAll("_","-"),context.profile[field])}}
  if(context.goal){setValue("objective",context.goal.objective);setValue("success-definition",context.goal.success_definition);setValue("target-date",context.goal.target_date)}
  setValue("competitors",context.competitors.map(item=>item.name).join("\n"));
  if(context.policy)document.querySelector(`input[name=level][value="${context.policy.level}"]`).checked=true;
  if(!context.site)step=1;
  else if(!context.profile)step=2;
  else if(!context.goal)step=4;
  else if(!context.policy)step=6;
  else step=7;
}

async function resume(){
  try{
    const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||"null");
    if(saved?.tenantId){context.tenantId=saved.tenantId;context.workspaceId=saved.workspaceId||null;const savedStep=Number(saved.step);const hasSavedStep=Number.isInteger(savedStep)&&savedStep>=0&&savedStep<=7;const tenant=await api(path(""),{headers:requestHeaders()});setValue("tenant-name",tenant.name);if(context.workspaceId){const businessContext=await api(path(`/workspaces/${context.workspaceId}/business-context`),{headers:requestHeaders()});populate(tenant,businessContext);if(hasSavedStep)step=savedStep;notice.textContent="Saved progress restored. Review or update any step."}else{step=0;notice.textContent="Your organization was saved. Add a workspace to continue."}notice.hidden=false}
  }catch(_failure){localStorage.removeItem(STORAGE_KEY);context={tenantId:null,workspaceId:null,site:null,profile:null,goal:null,competitors:[],policy:null};notice.textContent="We could not restore that saved navigation. Start again; no business data was changed.";notice.hidden=false}
  loading.hidden=true;form.hidden=false;render();
}

form.addEventListener("submit",async event=>{event.preventDefault();clearMessages();const section=document.querySelector(`.step[data-step="${step}"]`);const invalid=section.querySelector(":invalid");if(invalid){invalid.reportValidity();invalid.focus();return}setBusy(true);let completed=false;try{await saveCurrentStep();if(step<7){step+=1;saveNavigation();render()}else{completed=true;saveNavigation();notice.textContent="Setup complete and saved. Growth OS remains paused. Open your dashboard to review the workspace and choose what to do next.";notice.hidden=false}}catch(failure){showError(failure.message)}finally{setBusy(false);if(completed){nextButton.hidden=true;document.querySelector("#open-dashboard").hidden=false}}});
backButton.addEventListener("click",()=>{if(step>0){clearMessages();step-=1;render()}});
document.querySelector("#retry").addEventListener("click",()=>{clearMessages();nextButton.focus()});
resume();
