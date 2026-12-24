import { apiClient } from "./client";

export async function listPigs(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
  const { data } = await apiClient.get("/pigs", { params: cleanParams });
  return data;
}

export async function getPig(pigId) {
  const { data } = await apiClient.get(`/pigs/${pigId}`);
  return data;
}

export async function createPig(payload) {
  const { data } = await apiClient.post("/pigs", payload);
  return data;
}

export async function updatePig(pigId, payload) {
  const { data } = await apiClient.put(`/pigs/${pigId}`, payload);
  return data;
}

export async function deleteOrArchivePig(pigId, { archive = false } = {}) {
  const { data } = await apiClient.delete(`/pigs/${pigId}`, {
    params: { archive },
  });
  return data;
}

export async function getPigHistory(pigId) {
  const { data } = await apiClient.get(`/pigs/${pigId}/history`);
  return data;
}

export async function addPigWeight(pigId, payload) {
  const { data } = await apiClient.post(`/pigs/${pigId}/weights`, payload);
  return data;
}
