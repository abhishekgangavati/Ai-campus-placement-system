/* Authentication, role routing, and protected page guard */

window.CPM_AUTH = (function () {
  const ROLE_HOME = {
    student: "/student",
    recruiter: "/recruiter",
    mentor: "/mentor",
    admin: "/admin",
  };

  function homeForRole(role) {
    return ROLE_HOME[role] || "/";
  }

  async function requireRole(allowedRoles) {
    try {
      const data = await window.CPM_API.get("/api/auth/me");
      const user = data.user;
      window.CPM_API.setSession(window.CPM_API.getToken(), user);
      if (allowedRoles && !allowedRoles.includes(user.role)) {
        window.location.href = homeForRole(user.role);
        return null;
      }
      return user;
    } catch (_) {
      window.CPM_API.clearSession();
      window.location.href = "/login";
      return null;
    }
  }

  async function logout() {
    try {
      await window.CPM_API.post("/api/auth/logout", {});
    } catch (_) {}
    window.CPM_API.clearSession();
    window.location.href = "/login";
  }

  return { homeForRole, requireRole, logout };
})();
