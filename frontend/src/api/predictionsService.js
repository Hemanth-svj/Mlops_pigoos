import { apiClient } from "./client";

export async function fetchPredictionsOverview() {
  const { data } = await apiClient.get("/predictions/overview");
  return data;
}

export async function fetchPredictionHistory(limit = 30) {
  const { data } = await apiClient.get("/predictions/history", { params: { limit } });
  return data;
}

export async function predictBreedingSuccess(payload) {
  const { data } = await apiClient.post("/predictions/breeding-success", payload);
  return data;
}

export async function predictLitterSize(payload) {
  const { data } = await apiClient.post("/predictions/litter-size", payload);
  return data;
}

export async function predictFarrowingDate(payload) {
  const { data } = await apiClient.post("/predictions/farrowing-date", payload);
  return data;
}

export async function analyzeSequentialBreeding(payload) {
  const { data } = await apiClient.post("/predictions/sequential-analysis", payload);
  return data;
}

export async function predictHeatStressRisk(payload) {
  const { data } = await apiClient.post("/predictions/heat-stress-risk", payload);
  return data;
}
