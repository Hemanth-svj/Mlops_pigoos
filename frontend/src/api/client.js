/**
 * Centralized Axios API client configured via VITE_API_BASE_URL.
 * Injects JWT Bearer tokens and triggers automatic session reset on 401 responses.
 */
import axios from "axios";

export const TOKEN_STORAGE_KEY = "pigfarm_ai_access_token";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const reqUrl = error?.config?.url || "";
    const isAuthAttempt = reqUrl.includes("/auth/login") || reqUrl.includes("/auth/register");

    if (status === 401 && !isAuthAttempt) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      window.dispatchEvent(new CustomEvent("pigfarm:unauthorized"));
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error, fallback = "An unexpected error occurred.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item?.msg || JSON.stringify(item)).join("; ");
  }
  if (error?.message) return error.message;
  return fallback;
}
