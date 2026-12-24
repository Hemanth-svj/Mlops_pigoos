import { apiClient } from "./client";

function cleanParams(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
}

export async function getBiosecuritySummary() {
  const { data } = await apiClient.get("/biosecurity/summary");
  return data;
}

export async function getBiosecurityAnalytics(params = {}) {
  const { data } = await apiClient.get("/biosecurity/analytics", { params: cleanParams(params) });
  return data;
}

export async function exportBiosecurityCsv(params = {}) {
  const response = await apiClient.get("/biosecurity/export.csv", {
    params: cleanParams(params),
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "biosecurity_events_export.csv");
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function listBiosecurityEvents(params = {}) {
  const { data } = await apiClient.get("/biosecurity/events", { params: cleanParams(params) });
  return data;
}

export async function createBiosecurityEvent(payload) {
  const { data } = await apiClient.post("/biosecurity/events", payload);
  return data;
}

export async function updateBiosecurityEvent(eventId, payload) {
  const { data } = await apiClient.put(`/biosecurity/events/${eventId}`, payload);
  return data;
}

export async function resolveBiosecurityEvent(eventId, payload) {
  const { data } = await apiClient.patch(`/biosecurity/events/${eventId}/resolve`, payload);
  return data;
}

export async function listVisitors(params = {}) {
  const { data } = await apiClient.get("/biosecurity/visitors", { params: cleanParams(params) });
  return data;
}

export async function registerVisitor(payload) {
  const { data } = await apiClient.post("/biosecurity/visitors", payload);
  return data;
}

export async function recordVisitorExit(visitorId, payload = {}) {
  const { data } = await apiClient.patch(`/biosecurity/visitors/${visitorId}/exit`, payload);
  return data;
}

export async function getQuarantineOverview() {
  const { data } = await apiClient.get("/biosecurity/quarantine");
  return data;
}

export async function startQuarantine(payload) {
  const { data } = await apiClient.post("/biosecurity/quarantine", payload);
  return data;
}

export async function listCleaningTasks(params = {}) {
  const { data } = await apiClient.get("/biosecurity/cleaning-tasks", {
    params: cleanParams(params),
  });
  return data;
}

export async function createCleaningTask(payload) {
  const { data } = await apiClient.post("/biosecurity/cleaning-tasks", payload);
  return data;
}

export async function completeCleaningTask(taskId, payload = {}) {
  const { data } = await apiClient.patch(`/biosecurity/cleaning-tasks/${taskId}/complete`, payload);
  return data;
}

export async function listAnimalMovements(params = {}) {
  const { data } = await apiClient.get("/biosecurity/movements", { params: cleanParams(params) });
  return data;
}

export async function createAnimalMovement(payload) {
  const { data } = await apiClient.post("/biosecurity/movements", payload);
  return data;
}
