// Smart Solar — shared API helper
// Change this if your backend runs somewhere other than localhost:5000
const API_BASE = "http://127.0.0.1:5000";

const Auth = {
  getToken() { return localStorage.getItem("ss_token"); },
  getUser() {
    const raw = localStorage.getItem("ss_user");
    return raw ? JSON.parse(raw) : null;
  },
  setSession(token, user) {
    localStorage.setItem("ss_token", token);
    localStorage.setItem("ss_user", JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem("ss_token");
    localStorage.removeItem("ss_user");
  },
  isLoggedIn() { return !!this.getToken(); },
  requireLogin(redirectTo) {
    if (!this.isLoggedIn()) {
      window.location.href = `auth.html?next=${encodeURIComponent(redirectTo || window.location.pathname)}`;
    }
  },
  requireRole(role) {
    const user = this.getUser();
    if (!user || user.role !== role) {
      window.location.href = "index.html";
    }
  },
};

async function apiFetch(path, options = {}) {
  const headers = options.headers || {};
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const token = Auth.getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  let data = null;
  try { data = await res.json(); } catch (e) { /* no body */ }

  if (!res.ok) {
    const message = (data && data.error) || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}

function showError(elId, message) {
  const el = document.getElementById(elId);
  if (!el) return;
  el.textContent = message;
  el.style.display = "block";
}
function hideError(elId) {
  const el = document.getElementById(elId);
  if (el) el.style.display = "none";
}

function fmtNum(n, decimals = 0) {
  if (n === null || n === undefined) return "-";
  return Number(n).toLocaleString(undefined, { maximumFractionDigits: decimals, minimumFractionDigits: decimals });
}

const SHADING_LABELS = { 0: "Full sun", 1: "Partial shade", 2: "Heavy shade" };
const STATUS_LABELS = {
  pending: "Pending", confirmed: "Confirmed", in_progress: "In progress",
  completed: "Completed", cancelled: "Cancelled",
};
