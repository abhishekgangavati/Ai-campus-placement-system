/* Recruiter Portal Logic */

(async function () {
  const user = await CPM_AUTH.requireRole(["recruiter"]);
  if (!user) return;

  const { escapeHtml, statusBadge, scorePill, formatDate, toast, openModal, closeModal } = CPM_UI;
  document.getElementById("sidebarUserName").textContent = user.name;
  document.getElementById("sidebarUserEmail").textContent = user.email;

  let company = null;
  let drives = [];

  const nav = CPM_UI.setupSidebarNavigation("dashboard", (view) => {
    if (view === "drives") loadDrives();
    if (view === "applicants") loadApplicantSelect();
    if (view === "notifications") loadNotifs();
  });

  document.getElementById("dashManageBtn").addEventListener("click", () => nav.activate("drives"));
  document.getElementById("quickNewDriveBtn").addEventListener("click", () => openDriveModal());
  document.getElementById("newDriveBtn").addEventListener("click", () => openDriveModal());

  async function loadCompany() {
    const res = await CPM_API.get("/api/companies/me");
    company = res.company;
    document.getElementById("cpName").value = company.company_name || "";
    document.getElementById("cpIndustry").value = company.industry || "";
    document.getElementById("cpWebsite").value = company.website || "";
    document.getElementById("cpLocation").value = company.location || "";
    document.getElementById("cpContact").value = company.contact_details || "";
    document.getElementById("cpDesc").value = company.description || "";
    document.getElementById("compStatusBadge").innerHTML = statusBadge(company.approval_status);

    const banner = document.getElementById("companyApprovalBanner");
    banner.innerHTML = company.approval_status === "approved"
      ? ""
      : `<div class="alert alert-warning">Your company profile is currently <strong>${escapeHtml(company.approval_status)}</strong>. Placement officers must approve your profile before new drives are published to students.</div>`;
  }

  document.getElementById("companyForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await CPM_API.put("/api/companies/me", {
        company_name: document.getElementById("cpName").value.trim(),
        industry: document.getElementById("cpIndustry").value.trim(),
        website: document.getElementById("cpWebsite").value.trim(),
        location: document.getElementById("cpLocation").value.trim(),
        contact_details: document.getElementById("cpContact").value.trim(),
        description: document.getElementById("cpDesc").value.trim(),
      });
      company = res.company;
      toast("Company profile saved.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  async function loadDrives() {
    const res = await CPM_API.get("/api/jobs?mine=1");
    drives = res.jobs || [];
    const totalApplicants = drives.reduce((s, j) => s + Number(j.applicant_count || 0), 0);
    const publishedCount = drives.filter((j) => j.status === "published").length;

    document.getElementById("recKpis").innerHTML = `
      <div class="kpi-card accent"><div class="kpi-label">Active Drives</div><div class="kpi-value">${publishedCount}</div><div class="kpi-meta">${drives.length} total drives</div></div>
      <div class="kpi-card"><div class="kpi-label">Total Applicants</div><div class="kpi-value">${totalApplicants}</div><div class="kpi-meta">eligible submissions</div></div>
      <div class="kpi-card"><div class="kpi-label">Approval Status</div><div class="kpi-value" style="font-size:1.3rem;text-transform:capitalize;">${escapeHtml(company ? company.approval_status : "—")}</div><div class="kpi-meta">${escapeHtml(company ? company.company_name : "")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Pending Drives</div><div class="kpi-value">${drives.filter((j) => j.status === "pending_approval").length}</div><div class="kpi-meta">awaiting admin review</div></div>
    `;

    const tableHtml = drives.length
      ? `<div class="table-wrap"><table>
          <thead><tr><th>Role Title</th><th>Type</th><th>Min CGPA</th><th>Deadline</th><th>Applicants</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${drives.map((j) => `<tr>
              <td><strong>${escapeHtml(j.title)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(j.location)} &bull; ${escapeHtml(j.compensation || "TBD")}</div></td>
              <td>${escapeHtml(j.role_type)}</td>
              <td>${Number(j.eligibility_rules?.min_cgpa ?? 0).toFixed(1)}</td>
              <td>${formatDate(j.application_deadline)}</td>
              <td class="tabular-nums"><strong>${j.applicant_count || 0}</strong></td>
              <td>${statusBadge(j.status)}</td>
              <td style="white-space:nowrap;">
                <button class="btn btn-primary btn-sm" data-open-apps="${j.id}">Review</button>
                <button class="btn btn-outline btn-sm" data-edit-job="${j.id}">Edit</button>
              </td>
            </tr>`).join("")}
          </tbody>
        </table></div>`
      : `<div class="empty-state"><h4>No drives yet</h4><p>Create your first placement drive to begin receiving applications.</p></div>`;

    document.getElementById("recDashDrives").innerHTML = tableHtml;
    document.getElementById("recDrivesTable").innerHTML = tableHtml;

    document.querySelectorAll("[data-open-apps]").forEach((b) =>
      b.addEventListener("click", () => {
        nav.activate("applicants");
        setTimeout(() => {
          const sel = document.getElementById("applicantDriveSelect");
          sel.value = b.dataset.openApps;
          loadApplicants(Number(b.dataset.openApps));
        }, 30);
      })
    );
    document.querySelectorAll("[data-edit-job]").forEach((b) =>
      b.addEventListener("click", () => {
        const j = drives.find((x) => x.id === Number(b.dataset.editJob));
        openDriveModal(j);
      })
    );
  }

  function openDriveModal(existing = null) {
    const r = (existing && existing.eligibility_rules) || {};
    openModal(
      existing ? "Edit Placement Drive" : "Create Placement Drive",
      `<div class="form-grid">
        <div class="form-group full"><label>Role title</label><input id="mdTitle" value="${escapeHtml(existing?.title || "")}" placeholder="e.g., Software Engineer — Backend" /></div>
        <div class="form-group"><label>Role type</label><select id="mdType"><option ${existing?.role_type === "Full-Time" ? "selected" : ""}>Full-Time</option><option ${existing?.role_type === "Internship" ? "selected" : ""}>Internship</option></select></div>
        <div class="form-group"><label>Compensation / CTC</label><input id="mdComp" value="${escapeHtml(existing?.compensation || "")}" placeholder="e.g., 9.0 LPA" /></div>
        <div class="form-group"><label>Location</label><input id="mdLoc" value="${escapeHtml(existing?.location || "Bengaluru / Hybrid")}" /></div>
        <div class="form-group"><label>Application deadline</label><input type="date" id="mdDead" value="${escapeHtml((existing?.application_deadline || "").slice(0, 10))}" /></div>
        <div class="form-group full"><label>Required skills (comma-separated)</label><input id="mdSkills" value="${escapeHtml((existing?.required_skills || []).join(", "))}" placeholder="Python, Flask, SQL, REST APIs, Git" /></div>
        <div class="form-group"><label>Eligible branches (comma-separated or ALL)</label><input id="mdBranches" value="${escapeHtml((r.allowed_branches || ["CSE", "ISE", "ECE"]).join(", "))}" /></div>
        <div class="form-group"><label>Minimum CGPA</label><input type="number" step="0.1" min="0" max="10" id="mdCgpa" value="${escapeHtml(r.min_cgpa ?? 7.0)}" /></div>
        <div class="form-group"><label>Max active backlogs</label><input type="number" min="0" id="mdBacklogs" value="${escapeHtml(r.max_backlogs ?? 0)}" /></div>
        <div class="form-group"><label>Allowed batch years</label><input id="mdBatches" value="${escapeHtml((r.allowed_batches || [2027]).join(", "))}" /></div>
        <div class="form-group"><label>Publication status</label><select id="mdStatus">
          <option value="published" ${existing?.status === "published" ? "selected" : ""}>Published (requires approved company)</option>
          <option value="pending_approval" ${existing?.status === "pending_approval" ? "selected" : ""}>Pending Admin Approval</option>
          <option value="draft" ${existing?.status === "draft" ? "selected" : ""}>Draft</option>
          <option value="closed" ${existing?.status === "closed" ? "selected" : ""}>Closed</option>
        </select></div>
        <div class="form-group full"><label>Job description</label><textarea id="mdDesc">${escapeHtml(existing?.description || "")}</textarea></div>
      </div>`,
      `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Cancel</button>
       <button class="btn btn-primary btn-sm" id="mdSaveBtn">${existing ? "Save Changes" : "Create Drive"}</button>`
    );
    document.getElementById("mdSaveBtn").addEventListener("click", async () => {
      const payload = {
        title: document.getElementById("mdTitle").value.trim(),
        role_type: document.getElementById("mdType").value,
        compensation: document.getElementById("mdComp").value.trim(),
        location: document.getElementById("mdLoc").value.trim(),
        application_deadline: document.getElementById("mdDead").value || null,
        required_skills: document.getElementById("mdSkills").value,
        description: document.getElementById("mdDesc").value.trim(),
        status: document.getElementById("mdStatus").value,
        eligibility_rules: {
          allowed_branches: document.getElementById("mdBranches").value,
          min_cgpa: Number(document.getElementById("mdCgpa").value || 0),
          max_backlogs: Number(document.getElementById("mdBacklogs").value || 0),
          allowed_batches: document.getElementById("mdBatches").value.split(",").map((x) => x.trim()).filter(Boolean),
        },
      };
      try {
        const res = existing
          ? await CPM_API.put(`/api/jobs/${existing.id}`, payload)
          : await CPM_API.post("/api/jobs", payload);
        toast(res.message, "success");
        closeModal();
        loadDrives();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  function loadApplicantSelect() {
    const sel = document.getElementById("applicantDriveSelect");
    if (!drives.length) {
      sel.innerHTML = `<option value="">No drives created</option>`;
      document.getElementById("applicantsListWrap").innerHTML = `<div class="empty-state"><p>Create a placement drive to review applicants.</p></div>`;
      return;
    }
    const prev = sel.value;
    sel.innerHTML = drives.map((j) => `<option value="${j.id}">${escapeHtml(j.title)} (${j.applicant_count || 0})</option>`).join("");
    const activeId = prev && drives.some((j) => String(j.id) === prev) ? Number(prev) : drives[0].id;
    sel.value = String(activeId);
    loadApplicants(activeId);
  }

  document.getElementById("applicantDriveSelect").addEventListener("change", (e) => {
    if (e.target.value) loadApplicants(Number(e.target.value));
  });

  async function loadApplicants(jobId) {
    const wrap = document.getElementById("applicantsListWrap");
    wrap.innerHTML = `<div class="skeleton" style="height:120px;"></div>`;
    try {
      const res = await CPM_API.get(`/api/jobs/${jobId}/applicants`);
      const apps = res.applicants || [];
      if (!apps.length) {
        wrap.innerHTML = `<div class="empty-state"><h4>No applicants yet</h4><p>Eligible student applications for this drive will appear here.</p></div>`;
        return;
      }
      wrap.innerHTML = `<div class="table-wrap"><table>
        <thead><tr><th>Candidate</th><th>Branch / CGPA</th><th>Similarity*</th><th>Matched / Missing Skills</th><th>Status</th><th>Decision</th></tr></thead>
        <tbody>
          ${apps.map((a) => `<tr>
            <td><strong>${escapeHtml(a.student_name)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(a.usn)} &bull; ${escapeHtml(a.student_email)}</div></td>
            <td>${escapeHtml(a.department)}<div style="font-size:0.78rem;color:var(--text-muted);">CGPA ${a.cgpa.toFixed(2)} &bull; BL: ${a.backlog_count}</div></td>
            <td>${scorePill(a.similarity_score)}<div style="font-size:0.74rem;color:var(--text-muted);">${escapeHtml(a.alignment_band)}</div></td>
            <td style="max-width:260px;">
              <div class="chip-list">
                ${(a.matched_skills || []).slice(0, 4).map((s) => `<span class="chip chip-match" style="font-size:0.72rem;padding:0.15rem 0.5rem;">${escapeHtml(s)}</span>`).join("")}
                ${(a.missing_skills || []).slice(0, 3).map((s) => `<span class="chip chip-missing" style="font-size:0.72rem;padding:0.15rem 0.5rem;">-${escapeHtml(s)}</span>`).join("")}
              </div>
            </td>
            <td>${statusBadge(a.status)}</td>
            <td style="white-space:nowrap;">
              <select data-status-for="${a.application_id}" style="width:auto;min-width:130px;padding:0.35rem 0.5rem;font-size:0.82rem;">
                ${["submitted", "under_review", "shortlisted", "selected", "rejected"].map((s) => `<option value="${s}" ${a.status === s ? "selected" : ""}>${s.replace("_", " ")}</option>`).join("")}
              </select>
              <button class="btn btn-primary btn-sm" data-save-status="${a.application_id}">Save</button>
            </td>
          </tr>`).join("")}
        </tbody>
      </table></div>`;

      wrap.querySelectorAll("[data-save-status]").forEach((btn) =>
        btn.addEventListener("click", async () => {
          const aid = btn.dataset.saveStatus;
          const status = wrap.querySelector(`[data-status-for="${aid}"]`).value;
          try {
            await CPM_API.patch(`/api/applications/${aid}/status`, { status });
            toast(`Candidate status updated to ${status.replace("_", " ")}.`, "success");
            loadApplicants(jobId);
          } catch (err) {
            toast(err.message, "error");
          }
        })
      );
    } catch (err) {
      wrap.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
    }
  }

  async function loadNotifs() {
    const res = await CPM_API.get("/api/notifications");
    document.getElementById("recNotifs").innerHTML = (res.notifications || []).length
      ? res.notifications.map((n) => `<div class="notif-item ${n.read_at ? "" : "unread"}"><div><strong>${escapeHtml(n.title)}</strong><p style="margin:0.2rem 0 0;font-size:0.88rem;">${escapeHtml(n.message)}</p><small style="color:var(--text-muted);">${formatDate(n.created_at)}</small></div></div>`).join("")
      : `<div class="empty-state"><p>No notifications yet.</p></div>`;
  }
  document.getElementById("recMarkAllBtn").addEventListener("click", async () => {
    await CPM_API.post("/api/notifications/read-all", {});
    loadNotifs();
    toast("Notifications marked read.", "success");
  });

  await loadCompany();
  await loadDrives();
})();
