const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export function resolveAssetUrl(path) {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}${path}`;
}

const TOKEN_STORAGE_KEY = "civicpulse_admin_token";
const USER_STORAGE_KEY = "civicpulse_admin_user";

export function getStoredToken() {
  return sessionStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function getStoredAdminUser() {
  const raw = sessionStorage.getItem(USER_STORAGE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveAuthSession(token, user) {
  sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
}

export function clearAuthSession() {
  sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  sessionStorage.removeItem(USER_STORAGE_KEY);
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (options.auth && token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"] && options.body) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && options.auth) {
    clearAuthSession();
  }

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : null;

  if (!res.ok) {
    const message = data?.detail || `Request failed (${res.status})`;
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }

  return data;
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== "" && val !== "ALL") {
      qs.set(key, String(val));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const api = {
  getPublicOverview: () => request("/api/public/overview"),
  submitReport: (formData) =>
    request("/api/reports", {
      method: "POST",
      body: formData,
    }),
  submitDemoReport: (formData) =>
    request("/api/demo/reports", {
      method: "POST",
      body: formData,
    }),
  trackReport: (trackingId) =>
    request(`/api/reports/${encodeURIComponent(trackingId.trim())}`),

  adminLogin: (username, password) =>
    request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  demoLogin: () =>
    request("/api/auth/demo-login", {
      method: "POST",
    }),
  getAdminMe: () => request("/api/auth/me", { auth: true }),

  getDashboard: () => request("/api/admin/dashboard", { auth: true }),
  getAdminReports: (page = 1, pageSize = 10) =>
    request(`/api/admin/reports${buildQuery({ page, page_size: pageSize })}`, {
      auth: true,
    }),
  getIncidents: (params = {}) =>
    request(
      `/api/admin/incidents${buildQuery({
        category: params.category,
        severity: params.severity,
        status: params.status,
        sort_by: params.sortBy,
        page: params.page || 1,
        page_size: params.pageSize || 15,
      })}`,
      { auth: true }
    ),
  getIncidentDetail: (id) => request(`/api/admin/incidents/${id}`, { auth: true }),
  getMapData: (params = {}) =>
    request(
      `/api/admin/map${buildQuery({
        category: params.category,
        severity: params.severity,
        status: params.status,
        page: params.page || 1,
        page_size: params.pageSize || 25,
      })}`,
      { auth: true }
    ),
  getApprovals: (statusFilter = "ALL", page = 1, pageSize = 15) =>
    request(
      `/api/admin/approvals${buildQuery({
        status: statusFilter,
        page,
        page_size: pageSize,
      })}`,
      { auth: true }
    ),
  decideApproval: (approvalId, decision, notes) =>
    request(`/api/admin/approvals/${approvalId}/decision`, {
      method: "POST",
      auth: true,
      body: JSON.stringify({ decision, notes }),
    }),
  simulateDispatch: (incidentId) =>
    request(`/api/admin/incidents/${incidentId}/simulate-dispatch`, {
      method: "POST",
      auth: true,
    }),
  getAgentActivity: (phase = "ALL", page = 1, pageSize = 25) =>
    request(
      `/api/admin/activity${buildQuery({
        phase,
        page,
        page_size: pageSize,
      })}`,
      { auth: true }
    ),
  generateInsights: (forceRefresh = false) =>
    request(`/api/admin/insights/generate?force_refresh=${forceRefresh}`, {
      method: "POST",
      auth: true,
    }),
};
