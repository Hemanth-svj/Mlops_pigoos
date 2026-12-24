import { apiClient } from "./client";

export async function getBreedingSummary() {
  const { data } = await apiClient.get("/breeding/summary");
  return data;
}

export async function listBreedingRecords(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
  const { data } = await apiClient.get("/breeding", { params: cleanParams });
  return data;
}

export async function getBreedingRecord(recordId) {
  const { data } = await apiClient.get(`/breeding/${recordId}`);
  return data;
}

export async function createBreedingRecord(payload) {
  const { data } = await apiClient.post("/breeding", payload);
  return data;
}

export async function updateBreedingRecord(recordId, payload) {
  const { data } = await apiClient.put(`/breeding/${recordId}`, payload);
  return data;
}

export async function transitionBreedingStage(recordId, payload) {
  const { data } = await apiClient.patch(`/breeding/${recordId}/stage`, payload);
  return data;
}

export async function deleteBreedingRecord(recordId) {
  const { data } = await apiClient.delete(`/breeding/${recordId}`);
  return data;
}
