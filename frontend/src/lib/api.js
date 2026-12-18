// One small fetch wrapper for every call to the FastAPI backend.
// All data changes go through FastAPI; Supabase is used directly only for
// sign-in, realtime and file uploads (see auth.jsx, realtime.js, upload.js).

const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

let getToken = async () => null;
let onUnauthorized = () => {};

export function configureApi({ token, unauthorized }) {
  if (token) getToken = token;
  if (unauthorized) onUnauthorized = unauthorized;
}

export class ApiError extends Error {
  constructor(status, message, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

function query(params) {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => search.append(key, v));
    else search.append(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

function fieldName(loc) {
  const last = Array.isArray(loc) ? loc[loc.length - 1] : null;
  if (!last || last === "body" || typeof last === "number") return "";
  const words = String(last).replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function messageFrom(detail, status) {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d) => {
        const msg = String(d.msg || "is not valid").replace(/^Value error, /, "");
        const field = fieldName(d.loc);
        return field ? `${field}: ${msg}` : msg;
      })
      .join(" ");
  }
  if (status === 403) return "Your account can't do this.";
  if (status === 404) return "That record no longer exists.";
  if (status >= 500) return "The server hit an error. Try again in a moment.";
  return `The request failed (${status}).`;
}

async function request(method, path, { params, body, form } = {}) {
  const headers = {};
  // Configuration must load even if an old session is no longer readable.
  const token = path === "/api/auth/config" ? null : await getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`${BASE}${path}${query(params)}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "Can't reach the NestManager server. Check that the API is running.");
  }
  if (response.status === 204) return null;
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }
  if (!response.ok) {
    if (response.status === 401 && token) onUnauthorized();
    throw new ApiError(response.status, messageFrom(data?.detail, response.status), data?.detail);
  }
  return data;
}

export const api = {
  get: (path, params) => request("GET", path, { params }),
  post: (path, body, params) => request("POST", path, { body, params }),
  put: (path, body, params) => request("PUT", path, { body, params }),
  patch: (path, body, params) => request("PATCH", path, { body, params }),
  del: (path, params) => request("DELETE", path, { params }),
  upload: (path, form, params) => request("POST", path, { form, params }),
};
