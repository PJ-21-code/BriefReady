const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

async function apiRequest(path, { method = "GET", body, token } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(
      "Could not reach the BriefReady backend. Check that the API server is running and try again."
    );
  }

  if (response.status === 204) {
    return null;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // Non-JSON response handled below.
  }

  if (!response.ok) {
    const message =
      data && typeof data.detail === "string"
        ? data.detail
        : `Request failed (${response.status}). Please try again.`;
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }

  return data;
}

export function reviewRequestText(text) {
  return apiRequest("/api/review", { method: "POST", body: { text } });
}

export function registerUser(username, password) {
  return apiRequest("/api/auth/register", { method: "POST", body: { username, password } });
}

export function loginUser(username, password) {
  return apiRequest("/api/auth/login", { method: "POST", body: { username, password } });
}

export function listProjects(token) {
  return apiRequest("/api/projects", { token });
}

export function createProject(token, payload) {
  return apiRequest("/api/projects", { method: "POST", body: payload, token });
}

export function getProject(token, projectId) {
  return apiRequest(`/api/projects/${projectId}`, { token });
}

export function updateProject(token, projectId, payload) {
  return apiRequest(`/api/projects/${projectId}`, { method: "PUT", body: payload, token });
}

export function deleteProject(token, projectId) {
  return apiRequest(`/api/projects/${projectId}`, { method: "DELETE", token });
}
