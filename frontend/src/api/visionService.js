import { apiClient } from "./client";

export async function fetchVisionStatus() {
  const { data } = await apiClient.get("/vision/status");
  return data;
}

export async function fetchVisionAnalyses(params = {}) {
  const { data } = await apiClient.get("/vision/analyses", { params });
  return data;
}

export async function fetchVisionAnalysis(analysisId) {
  const { data } = await apiClient.get(`/vision/analyses/${analysisId}`);
  return data;
}

export async function analyzeImageUpload(formData) {
  const { data } = await apiClient.post("/vision/analyze-image", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60000,
  });
  return data;
}

export async function analyzeVideoUpload(formData) {
  const { data } = await apiClient.post("/vision/analyze-video", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60000,
  });
  return data;
}

export async function deleteVisionAnalysis(analysisId) {
  const { data } = await apiClient.delete(`/vision/analyses/${analysisId}`);
  return data;
}

export async function fetchAuthenticatedMediaBlobUrl(analysisId, kind) {
  const { data } = await apiClient.get(`/vision/media/${analysisId}/${kind}`, {
    responseType: "blob",
    timeout: 60000,
  });
  return URL.createObjectURL(data);
}
