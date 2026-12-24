import { apiClient } from "./client";

export async function getFarrowingSummary() {
  const { data } = await apiClient.get("/farrowing/summary");
  return data;
}

export async function listFarrowingRecords(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
  const { data } = await apiClient.get("/farrowing", { params: cleanParams });
  return data;
}

export async function getFarrowingRecord(recordId) {
  const { data } = await apiClient.get(`/farrowing/${recordId}`);
  return data;
}

export async function getFarrowingDetails(recordId) {
  const { data } = await apiClient.get(`/farrowing/${recordId}/details`);
  return data;
}

export async function createFarrowingRecord(payload) {
  const { data } = await apiClient.post("/farrowing", payload);
  return data;
}

export async function updateFarrowingRecord(recordId, payload) {
  const { data } = await apiClient.put(`/farrowing/${recordId}`, payload);
  return data;
}

export async function deleteFarrowingRecord(recordId) {
  const { data } = await apiClient.delete(`/farrowing/${recordId}`);
  return data;
}
