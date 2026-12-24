import { apiClient } from "./client";

export async function checkBootstrapStatus() {
  const { data } = await apiClient.get("/auth/bootstrap-status");
  if (typeof data?.has_users !== "boolean") {
    throw new Error("Invalid bootstrap status response from server.");
  }
  return data;
}

export async function loginWithCredentials({ username, password }) {
  const { data } = await apiClient.post("/auth/login", { username, password });
  if (!data?.access_token || !data?.user) {
    throw new Error("Invalid login response received from backend.");
  }
  return data;
}

export async function registerInitialAdmin({ username, email, full_name, password }) {
  const { data } = await apiClient.post("/auth/register", {
    username,
    email,
    full_name,
    password,
    role: "admin",
  });
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get("/auth/me");
  if (!data?.id || !data?.role) {
    throw new Error("Invalid user profile response.");
  }
  return data;
}

export async function logoutSession() {
  try {
    await apiClient.post("/auth/logout");
  } catch {
    // Token may already be expired; client clears local session regardless.
  }
}

export async function listUsers() {
  const { data } = await apiClient.get("/auth/users");
  return data;
}

export async function createUserAccount(payload) {
  const { data } = await apiClient.post("/auth/register", payload);
  return data;
}

export async function updateUserStatus(userId, isActive) {
  const { data } = await apiClient.patch(`/auth/users/${userId}/status`, { is_active: isActive });
  return data;
}

export async function updateUserRole(userId, role) {
  const { data } = await apiClient.patch(`/auth/users/${userId}/role`, { role });
  return data;
}

export async function fetchAuditLogs(params = {}) {
  const { data } = await apiClient.get("/audit-logs", { params });
  return data;
}

export async function fetchSystemDiagnostics() {
  const [apiHealth, dbHealth] = await Promise.all([
    apiClient.get("/health").then((r) => r.data).catch(() => null),
    apiClient.get("/health/database").then((r) => r.data).catch(() => null),
  ]);
  return { apiHealth, dbHealth };
}
