"use strict";
const STORAGE_KEY = "growth-os-onboarding-context";

function openOnboarding() {
  window.location.replace("/onboarding");
}

async function chooseCustomerEntry() {
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  } catch (_error) {
    localStorage.removeItem(STORAGE_KEY);
  }
  if (!saved?.tenantId || !saved?.workspaceId) {
    openOnboarding();
    return;
  }
  try {
    const response = await fetch(
      `/api/v1/tenants/${saved.tenantId}/workspaces/${saved.workspaceId}/onboarding-status`,
      {headers: {"X-Tenant-ID": saved.tenantId}},
    );
    if (!response.ok) {
      openOnboarding();
      return;
    }
    const status = await response.json();
    if (status.is_foundation_complete) {
      window.location.replace("/dashboard");
    } else {
      openOnboarding();
    }
  } catch (_error) {
    openOnboarding();
  }
}

chooseCustomerEntry();
