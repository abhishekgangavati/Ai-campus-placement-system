/* Shared UI utilities: XSS-safe escaping, toasts, modals, status badges, bar charts */

window.CPM_UI = (function () {
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatLabel(status) {
    return String(status || "unknown").replace(/_/g, " ");
  }

  function statusBadge(status) {
    const safe = String(status || "draft").toLowerCase();
    return `<span class="badge badge-${escapeHtml(safe)}">${escapeHtml(formatLabel(safe))}</span>`;
  }

  function scorePill(score) {
    if (score === null || score === undefined || Number.isNaN(Number(score))) {
      return `<span class="badge badge-draft">N/A</span>`;
    }
    const n = Number(score);
    const cls = n >= 70 ? "score-high" : n >= 45 ? "score-mid" : "score-low";
    return `<span class="score-pill ${cls}">${n.toFixed(1)}%</span>`;
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return escapeHtml(isoStr);
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  }

  function ensureToastContainer() {
    let el = document.getElementById("toastContainer");
    if (!el) {
      el = document.createElement("div");
      el.id = "toastContainer";
      el.className = "toast-container";
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    return el;
  }

  function toast(message, type = "info") {
    const wrap = ensureToastContainer();
    const t = document.createElement("div");
    t.className = `toast toast-${type}`;
    t.textContent = message;
    wrap.appendChild(t);
    setTimeout(() => {
      t.style.opacity = "0";
      t.style.transform = "translateY(8px)";
      t.style.transition = "all 200ms ease";
      setTimeout(() => t.remove(), 220);
    }, 3600);
  }

  function openModal(title, bodyHtml, footerHtml = "") {
    let backdrop = document.getElementById("globalModal");
    if (!backdrop) {
      backdrop = document.createElement("div");
      backdrop.id = "globalModal";
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `
        <div class="modal" role="dialog" aria-modal="true" aria-labelledby="globalModalTitle">
          <div class="modal-header">
            <h3 id="globalModalTitle" style="margin:0;font-size:1.12rem;"></h3>
            <button type="button" class="modal-close" aria-label="Close modal" id="globalModalClose">&times;</button>
          </div>
          <div class="modal-body" id="globalModalBody"></div>
          <div class="modal-footer" id="globalModalFooter"></div>
        </div>`;
      document.body.appendChild(backdrop);
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) closeModal();
      });
      backdrop.querySelector("#globalModalClose").addEventListener("click", closeModal);
    }
    backdrop.querySelector("#globalModalTitle").textContent = title;
    backdrop.querySelector("#globalModalBody").innerHTML = bodyHtml;
    const footerEl = backdrop.querySelector("#globalModalFooter");
    footerEl.innerHTML = footerHtml || `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Close</button>`;
    backdrop.classList.add("open");
    return backdrop;
  }

  function closeModal() {
    const backdrop = document.getElementById("globalModal");
    if (backdrop) backdrop.classList.remove("open");
  }

  function setupSidebarNavigation(defaultView, onViewChange) {
    const sidebar = document.getElementById("portalSidebar");
    const overlay = document.getElementById("sidebarOverlay");
    const toggle = document.getElementById("menuToggle");

    function closeMobileSidebar() {
      if (sidebar) sidebar.classList.remove("open");
      if (overlay) overlay.classList.remove("open");
    }

    if (toggle) {
      toggle.addEventListener("click", () => {
        if (window.matchMedia("(max-width: 820px)").matches) {
          sidebar.classList.toggle("open");
          overlay.classList.toggle("open");
        } else {
          document.body.classList.toggle("sidebar-collapsed");
          toggle.setAttribute("aria-label", document.body.classList.contains("sidebar-collapsed") ? "Expand navigation" : "Collapse navigation");
        }
      });
    }
    if (overlay) overlay.addEventListener("click", closeMobileSidebar);

    const buttons = document.querySelectorAll(".sidebar-link[data-view]");
    const panels = document.querySelectorAll(".view-panel[data-view-panel]");
    const titleEl = document.getElementById("topbarTitle");

    function activate(viewName) {
      buttons.forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
      panels.forEach((p) => p.classList.toggle("active", p.dataset.viewPanel === viewName));
      const activeBtn = Array.from(buttons).find((b) => b.dataset.view === viewName);
      if (activeBtn && titleEl) titleEl.textContent = activeBtn.dataset.title || activeBtn.textContent.trim();
      closeMobileSidebar();
      if (typeof onViewChange === "function") onViewChange(viewName);
    }

    buttons.forEach((btn) => btn.addEventListener("click", () => activate(btn.dataset.view)));
    const logoutBtn = document.getElementById("logoutBtn");
    if (logoutBtn) logoutBtn.addEventListener("click", () => window.CPM_AUTH.logout());

    activate(defaultView);
    return { activate };
  }

  function renderBarChart(items, maxVal) {
    if (!items || !items.length) {
      return `<div class="empty-state"><p>No chart data available yet.</p></div>`;
    }
    const peak = maxVal || Math.max(...items.map((i) => i.value), 1);
    return `<div class="bar-chart">
      ${items
        .map((item) => {
          const pct = Math.max(0, Math.min(100, (item.value / peak) * 100));
          return `
            <div class="bar-row">
              <div class="bar-row-label" title="${escapeHtml(item.label)}">${escapeHtml(item.label)}</div>
              <div class="progress-track">
                <div class="progress-fill ${item.colorClass || ""}" style="width:${pct.toFixed(1)}%"></div>
              </div>
              <div class="bar-row-value">${escapeHtml(item.display ?? item.value)}</div>
            </div>`;
        })
        .join("")}
    </div>`;
  }

  return {
    escapeHtml,
    formatLabel,
    statusBadge,
    scorePill,
    formatDate,
    toast,
    openModal,
    closeModal,
    setupSidebarNavigation,
    renderBarChart,
  };
})();
