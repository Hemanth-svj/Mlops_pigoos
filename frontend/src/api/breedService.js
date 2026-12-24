import { apiClient } from "./client";

export async function listBreeds(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
  const { data } = await apiClient.get("/breeds", { params: cleanParams });
  return data;
}

export async function getBreed(breedId) {
  const { data } = await apiClient.get(`/breeds/${breedId}`);
  return data;
}

export async function getBreedSummary(breedId) {
  const { data } = await apiClient.get(`/breeds/${breedId}/summary`);
  return data;
}

export async function getBreedPerformance() {
  const { data } = await apiClient.get("/breeds/performance");
  return data;
}

export async function createBreed(payload) {
  const { data } = await apiClient.post("/breeds", payload);
  return data;
}

export async function updateBreed(breedId, payload) {
  const { data } = await apiClient.put(`/breeds/${breedId}`, payload);
  return data;
}

export async function deleteBreed(breedId) {
  const { data } = await apiClient.delete(`/breeds/${breedId}`);
  return data;
}
