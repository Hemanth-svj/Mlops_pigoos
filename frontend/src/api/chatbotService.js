import { apiClient } from "./client";

export async function fetchChatbotStatus() {
  const { data } = await apiClient.get("/chatbot/status");
  return data;
}

export async function listChatSessions() {
  const { data } = await apiClient.get("/chatbot/sessions");
  return data;
}

export async function createChatSession(title = "Farming Assistant Chat") {
  const { data } = await apiClient.post("/chatbot/sessions", { title });
  return data;
}

export async function fetchSessionMessages(sessionId) {
  const { data } = await apiClient.get(`/chatbot/sessions/${sessionId}/messages`);
  return data;
}

export async function clearSessionMessages(sessionId) {
  const { data } = await apiClient.delete(`/chatbot/sessions/${sessionId}/messages`);
  return data;
}

export async function deleteChatSession(sessionId) {
  const { data } = await apiClient.delete(`/chatbot/sessions/${sessionId}`);
  return data;
}

export async function sendChatMessage(payload) {
  const { data } = await apiClient.post("/chatbot/message", payload, {
    timeout: 30000,
  });
  return data;
}
