import { apiClient } from "./client";

function cleanParams(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  );
}

export async function listLocations(params = {}) {
  const { data } = await apiClient.get("/locations", { params: cleanParams(params) });
  return data;
}

export async function createLocation(payload) {
  const { data } = await apiClient.post("/locations", payload);
  return data;
}

export async function updateLocation(locationId, payload) {
  const { data } = await apiClient.put(`/locations/${locationId}`, payload);
  return data;
}
