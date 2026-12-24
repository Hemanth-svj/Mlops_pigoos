import { apiClient } from "./client";

function cleanQuery(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
}

export async function listPurchaseCategories() {
  const { data } = await apiClient.get("/purchases/categories");
  return data;
}

export async function getPurchaseSummary() {
  const { data } = await apiClient.get("/purchases/summary");
  return data;
}

export async function getPurchaseAnalytics(params = {}) {
  const { data } = await apiClient.get("/purchases/analytics", { params: cleanQuery(params) });
  return data;
}

export async function listPurchases(params = {}) {
  const { data } = await apiClient.get("/purchases", { params: cleanQuery(params) });
  return data;
}

export async function getPurchase(purchaseId) {
  const { data } = await apiClient.get(`/purchases/${purchaseId}`);
  return data;
}

export async function createPurchase(payload) {
  const { data } = await apiClient.post("/purchases", payload);
  return data;
}

export async function updatePurchase(purchaseId, payload) {
  const { data } = await apiClient.put(`/purchases/${purchaseId}`, payload);
  return data;
}

export async function deletePurchase(purchaseId) {
  const { data } = await apiClient.delete(`/purchases/${purchaseId}`);
  return data;
}

export async function getPurchasePayments(purchaseId) {
  const { data } = await apiClient.get(`/purchases/${purchaseId}/payments`);
  return data;
}

export async function addPurchasePayment(purchaseId, payload) {
  const { data } = await apiClient.post(`/purchases/${purchaseId}/payments`, payload);
  return data;
}

export async function uploadPurchaseInvoice(purchaseId, file) {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post(`/purchases/${purchaseId}/invoice`, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function downloadPurchaseInvoice(purchaseId, fallbackName = "invoice") {
  const response = await apiClient.get(`/purchases/${purchaseId}/invoice`, {
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", fallbackName);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function exportPurchasesCsv(params = {}) {
  const response = await apiClient.get("/purchases/export.csv", {
    params: cleanQuery(params),
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "farm_purchases_export.csv");
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}
