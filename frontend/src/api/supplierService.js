import { apiClient } from "./client";

export async function listSuppliers(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
  const { data } = await apiClient.get("/suppliers", { params: cleanParams });
  return data;
}

export async function createSupplier(payload) {
  const { data } = await apiClient.post("/suppliers", payload);
  return data;
}

export async function getSupplierDetail(supplierId) {
  const { data } = await apiClient.get(`/suppliers/${supplierId}`);
  return data;
}

export async function updateSupplier(supplierId, payload) {
  const { data } = await apiClient.put(`/suppliers/${supplierId}`, payload);
  return data;
}

export async function deleteSupplier(supplierId, archive = false) {
  const { data } = await apiClient.delete(`/suppliers/${supplierId}`, {
    params: archive ? { archive: true } : undefined,
  });
  return data;
}
