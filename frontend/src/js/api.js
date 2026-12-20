/* Shared API client communicating strictly with backend REST APIs */

window.CPM_API = (function () {
  const TOKEN_KEY = "cpm_auth_token";
  const USER_KEY = "cpm_auth_user";

  function getBaseUrl() {
    return window.CPM_API_BASE || "";
  }

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || "";
    } catch (_) {
      return "";
    }
  }

  function setSession(token, user) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    } catch (_) {}
  }

  function clearSession() {
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    } catch (_) {}
  }

  function getCachedUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  async function request(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    const token = getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const isFormData = options.body instanceof FormData;
    if (!isFormData && options.body && typeof options.body === "object") {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(options.body);
    }

    const res = await fetch(`${getBaseUrl()}${path}`, {
      ...options,
      headers,
      credentials: "same-origin",
    });

    let data = {};
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await res.json();
    } else if (res.ok) {
      return res;
    }

    if (!res.ok) {
      const errObj = data.error || {};
      const err = new Error(errObj.message || `Request failed (${res.status})`);
      err.status = res.status;
      err.code = errObj.code || "HTTP_ERROR";
      err.fieldErrors = errObj.field_errors || {};
      throw err;
    }
    return data;
  }

  return {
    request,
    get: (p) => request(p, { method: "GET" }),
    post: (p, body) => request(p, { method: "POST", body }),
    put: (p, body) => request(p, { method: "PUT", body }),
    patch: (p, body) => request(p, { method: "PATCH", body }),
    del: (p) => request(p, { method: "DELETE" }),
    upload: (p, formData) => request(p, { method: "POST", body: formData }),
    getToken,
    setSession,
    clearSession,
    getCachedUser,
  };
})();
