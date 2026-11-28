const BASE_URL = "http://127.0.0.1:8001";

// ---------------- AUTH TOKEN HELPERS ----------------

export function getStoredToken() {
  return localStorage.getItem("uniassist_token") || "";
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("uniassist_token", token);
  } else {
    localStorage.removeItem("uniassist_token");
  }
}

export function getStoredUser() {
  const raw = localStorage.getItem("uniassist_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function setStoredUser(user) {
  if (user) {
    localStorage.setItem("uniassist_user", JSON.stringify(user));
  } else {
    localStorage.removeItem("uniassist_user");
  }
}

function getAuthHeaders(extra = {}) {
  const token = getStoredToken();
  const headers = { ...extra };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

// ---------------- SYSTEM HEALTH ----------------

export async function checkHealth() {
  try {
    const res = await fetch(`${BASE_URL}/health`);
    if (!res.ok) return false;
    const data = await res.json();
    return data.status === "ok";
  } catch {
    return false;
  }
}

// ---------------- AUTHENTICATION ----------------

export async function loginUser(username, password) {
  const res = await fetch(`${BASE_URL}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Login failed" }));
    throw new Error(err.detail || "Invalid username or password");
  }

  const data = await res.json();
  setStoredToken(data.token);
  setStoredUser(data.user);
  return data;
}

export async function getCurrentUser() {
  const token = getStoredToken();
  if (!token) return null;

  try {
    const res = await fetch(`${BASE_URL}/api/auth/me`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) {
      setStoredToken(null);
      setStoredUser(null);
      return null;
    }
    const data = await res.json();
    setStoredUser(data.user);
    return data.user;
  } catch {
    return null;
  }
}

export async function logoutUser() {
  try {
    await fetch(`${BASE_URL}/api/auth/logout`, {
      method: "POST",
      headers: getAuthHeaders(),
    });
  } catch {
    // Ignore network error on logout
  }
  setStoredToken(null);
  setStoredUser(null);
}

// ---------------- USER MANAGEMENT (ADMIN ONLY) ----------------

export async function listUsers() {
  const res = await fetch(`${BASE_URL}/api/users`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error("Failed to load users list");
  return await res.json();
}

export async function createNewUser({ username, password, role = "user", email = "" }) {
  const res = await fetch(`${BASE_URL}/api/users`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ username, password, role, email }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to create user" }));
    throw new Error(err.detail || "Failed to create user");
  }
  return await res.json();
}

export async function deleteUser(userId) {
  const res = await fetch(`${BASE_URL}/api/users/${userId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to delete user" }));
    throw new Error(err.detail || "Failed to delete user");
  }
  return await res.json();
}

// ---------------- DOCUMENT MANAGEMENT (ADMIN ONLY) ----------------

export async function listDocuments({ search = "", category = "", file_type = "", limit = 600, offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (search) params.append("search", search);
  if (category) params.append("category", category);
  if (file_type) params.append("file_type", file_type);
  params.append("limit", limit.toString());
  params.append("offset", offset.toString());

  const res = await fetch(`${BASE_URL}/api/documents?${params.toString()}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to load documents" }));
    throw new Error(err.detail || "Failed to load documents");
  }
  return await res.json();
}

export async function createDocument(payload) {
  const res = await fetch(`${BASE_URL}/api/documents`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to create document" }));
    throw new Error(err.detail || "Failed to create document");
  }
  return await res.json();
}

export async function uploadDocumentFile(file, category = "Academic", metadata = {}) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("category", category);
  if (metadata.title) formData.append("title", metadata.title);
  if (metadata.document_type) formData.append("document_type", metadata.document_type);

  const token = getStoredToken();
  const headers = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE_URL}/api/documents/upload`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "File upload failed" }));
    throw new Error(err.detail || "File upload failed");
  }
  return await res.json();
}

export async function previewUrlDocument(payload) {
  const res = await fetch(`${BASE_URL}/api/documents/from-url/preview`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to convert webpage URL" }));
    throw new Error(err.detail || "Failed to convert webpage URL");
  }
  return await res.json();
}

export async function ingestUrlDocument(payload) {
  const res = await fetch(`${BASE_URL}/api/documents/from-url`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to ingest webpage URL" }));
    throw new Error(err.detail || "Failed to ingest webpage URL");
  }
  return await res.json();
}

export async function getDocumentDetails(sourcePath) {
  const encoded = encodeURIComponent(sourcePath);
  const res = await fetch(`${BASE_URL}/api/documents/${encoded}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Document not found" }));
    throw new Error(err.detail || "Document not found");
  }
  return await res.json();
}

export async function updateDocument(sourcePath, payload) {
  const encoded = encodeURIComponent(sourcePath);
  const res = await fetch(`${BASE_URL}/api/documents/${encoded}`, {
    method: "PUT",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to update document" }));
    throw new Error(err.detail || "Failed to update document");
  }
  return await res.json();
}

export async function deleteDocument(sourcePath) {
  const encoded = encodeURIComponent(sourcePath);
  const res = await fetch(`${BASE_URL}/api/documents/${encoded}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to delete document" }));
    throw new Error(err.detail || "Failed to delete document");
  }
  return await res.json();
}

export async function previewMetadata(content, filename = "document.md") {
  const res = await fetch(`${BASE_URL}/api/documents/preview-metadata`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ content, filename }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Metadata generation failed" }));
    throw new Error(err.detail || "Metadata generation failed");
  }
  return await res.json();
}

// ---------------- SESSIONS & CHAT (PER-USER) ----------------

export async function getSessions() {
  try {
    const res = await fetch(`${BASE_URL}/sessions`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) return [];
    const data = await res.json();
    return data.sessions || [];
  } catch {
    return [];
  }
}

export async function getSessionHistory(sessionId) {
  try {
    const res = await fetch(`${BASE_URL}/sessions/${sessionId}`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) return [];
    const data = await res.json();
    return data.history || [];
  } catch {
    return [];
  }
}

export async function deleteSession(sessionId) {
  try {
    await fetch(`${BASE_URL}/sessions/${sessionId}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
  } catch (err) {
    console.error("Failed to delete session", err);
  }
}

// ---------------- EVENTS ----------------

export async function getEvents() {
  try {
    const res = await fetch(`${BASE_URL}/events`);
    if (!res.ok) return { events: [], count: 0 };
    return await res.json();
  } catch (err) {
    console.error("Failed to fetch campus events", err);
    return { events: [], count: 0 };
  }
}

export async function refreshEvents() {
  try {
    const res = await fetch(`${BASE_URL}/events/refresh`, { method: "POST" });
    if (!res.ok) return { events: [], count: 0 };
    return await res.json();
  } catch (err) {
    console.error("Failed to refresh campus events", err);
    return { events: [], count: 0 };
  }
}

// ---------------- STREAM CHAT ----------------

export async function streamChat(
  { query, top_k = 5, rerank = false, collection_name = "documents_collection", session_id = "" },
  handlers,
  signal
) {
  const res = await fetch(`${BASE_URL}/chat/stream`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ query, top_k, rerank, collection_name, session_id }),
    signal,
  });

  if (!res.ok || !res.body) {
    throw new Error(`Request failed with status ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop();

    for (const rawEvent of events) {
      if (!rawEvent.trim()) continue;
      dispatchEvent(rawEvent, handlers);
    }
  }

  if (buffer.trim()) {
    dispatchEvent(buffer, handlers);
  }
}

function dispatchEvent(rawEvent, handlers) {
  const lines = rawEvent.split("\n");
  let eventType = "message";
  let dataStr = "";

  for (const line of lines) {
    if (line.startsWith("event:")) {
      eventType = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataStr += line.slice(5).trim();
    }
  }

  if (!dataStr) return;

  let data;
  try {
    data = JSON.parse(dataStr);
  } catch {
    return;
  }

  switch (eventType) {
    case "start":
      break;
    case "retrieval":
      handlers.onRetrieval?.(data);
      break;
    case "token":
      handlers.onToken?.(data);
      break;
    case "final":
      handlers.onFinal?.(data);
      break;
    case "error":
      handlers.onError?.(data);
      break;
    default:
      break;
  }
}
