import { apiClient } from "./client";

function cleanParams(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
}

export async function getReportsOverview(params = {}) {
  const { data } = await apiClient.get("/reports/overview", { params: cleanParams(params) });
  return data;
}

export async function getDatasetReadiness() {
  const { data } = await apiClient.get("/reports/dataset-readiness");
  return data;
}

export async function listReportArchive() {
  const { data } = await apiClient.get("/reports/archive");
  return data;
}

export async function downloadReportExport({ module = "farm_summary", format = "csv", ...filters } = {}) {
  const response = await apiClient.get("/reports/export", {
    params: cleanParams({ module, format, ...filters }),
    responseType: "blob",
  });
  const ext = format === "xlsx" ? "xlsx" : format === "pdf" ? "pdf" : "csv";
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `pigfarm_${module}_${new Date().toISOString().split("T")[0]}.${ext}`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}
