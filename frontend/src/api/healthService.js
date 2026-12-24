import { apiClient } from "./client";

export async function getHealthSummary() {
  const { data } = await apiClient.get("/health/summary");
  return data;
}

export async function listQuarantinedPigs() {
  const { data } = await apiClient.get("/health/quarantined");
  return data;
}

export async function releaseQuarantine(pigId, payload) {
  const { data } = await apiClient.patch(`/health/quarantine/${pigId}/release`, payload);
  return data;
}

export async function listHealthRecords(params = {}) {
  const { data } = await apiClient.get("/health/records", { params });
  return data;
}

export async function getHealthRecord(recordId) {
  const { data } = await apiClient.get(`/health/${recordId}`);
  return data;
}

export async function createHealthRecord(payload) {
  const { data } = await apiClient.post("/health", payload);
  return data;
}

export async function updateHealthRecord(recordId, payload) {
  const { data } = await apiClient.put(`/health/${recordId}`, payload);
  return data;
}

export async function deleteHealthRecord(recordId) {
  const { data } = await apiClient.delete(`/health/${recordId}`);
  return data;
}
