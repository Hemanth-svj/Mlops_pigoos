import { apiClient } from "./client";

export async function getVaccinationSummary() {
  const { data } = await apiClient.get("/vaccinations/summary");
  return data;
}

export async function getVaccinationReminders(params = {}) {
  const { data } = await apiClient.get("/vaccinations/reminders", { params });
  return data;
}

export async function listVaccinations(params = {}) {
  const { data } = await apiClient.get("/vaccinations", { params });
  return data;
}

export async function getVaccination(recordId) {
  const { data } = await apiClient.get(`/vaccinations/${recordId}`);
  return data;
}

export async function createVaccination(payload) {
  const { data } = await apiClient.post("/vaccinations", payload);
  return data;
}

export async function updateVaccination(recordId, payload) {
  const { data } = await apiClient.put(`/vaccinations/${recordId}`, payload);
  return data;
}

export async function completeVaccination(recordId, payload) {
  const { data } = await apiClient.patch(`/vaccinations/${recordId}/complete`, payload);
  return data;
}

export async function deleteVaccination(recordId) {
  const { data } = await apiClient.delete(`/vaccinations/${recordId}`);
  return data;
}
