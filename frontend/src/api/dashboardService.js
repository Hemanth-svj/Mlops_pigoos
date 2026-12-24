import { apiClient } from "./client";

export async function fetchBackendHealth() {
  const { data } = await apiClient.get("/system/health");
  return data;
}

export async function fetchDatabaseHealth() {
  const { data } = await apiClient.get("/health/database");
  return data;
}

export async function fetchDashboardSummary() {
  const { data } = await apiClient.get("/dashboard/summary");
  if (!data?.kpis || !data?.charts) {
    throw new Error("Invalid dashboard summary payload received from server.");
  }
  return data;
}
