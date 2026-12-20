/* Placement Officer / Admin Portal Logic */

(async function () {
  const user = await CPM_AUTH.requireRole(["admin"]);
  if (!user) return;

  const { escapeHtml, statusBadge, scorePill, formatDate, toast, openModal, renderBarChart } = CPM_UI;
  document.getElementById("sidebarUserName").textContent = user.name;
  document.getElementById("sidebarUserEmail").textContent = user.email;

  CPM_UI.setupSidebarNavigation("dashboard", (view) => {
    if (view === "dashboard") loadAnalytics();
    if (view === "companies") loadCompanies();
    if (view === "drives") loadDrives();
    if (view === "students") loadStudents();
    if (view === "audit") loadAudit();
  });

  document.getElementById("adminDeptFilter").addEventListener("change", loadAnalytics);
  document.getElementById("exportCsvBtn").addEventListener("click", async () => {
    try {
      const token = CPM_API.getToken();
      const res = await fetch("/api/admin/export/placements.csv", {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error("Export failed.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "campus_placements_report.csv";
      a.click();
      URL.revokeObjectURL(url);
      toast("Placements CSV exported.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  async function loadAnalytics() {
    const dept = document.getElementById("adminDeptFilter").value;
    const res = await CPM_API.get(`/api/admin/analytics${dept ? `?department=${encodeURIComponent(dept)}` : ""}`);
    const k = res.kpis;
    document.getElementById("adminKpis").innerHTML = `
      <div class="kpi-card accent"><div class="kpi-label">Placement Rate</div><div class="kpi-value">${k.placement_rate}%</div><div class="kpi-meta">${k.placed_students} of ${k.total_students} students</div></div>
      <div class="kpi-card"><div class="kpi-label">Active Drives</div><div class="kpi-value">${k.active_drives}</div><div class="kpi-meta">${k.pending_drives} pending approval</div></div>
      <div class="kpi-card"><div class="kpi-label">Applications</div><div class="kpi-value">${k.total_applications}</div><div class="kpi-meta">${k.shortlisted_count} shortlisted</div></div>
      <div class="kpi-card"><div class="kpi-label">Offers / Companies</div><div class="kpi-value">${k.offers_count} <span style="font-size:1rem;font-weight:600;color:var(--text-muted);">/ ${k.total_companies}</span></div><div class="kpi-meta">${k.pending_companies} company pending</div></div>
    `;
    document.getElementById("metricDefNote").textContent = `Metric definition — Placed Student: ${res.metric_definitions.placed_student}`;

    document.getElementById("deptChart").innerHTML = renderBarChart(
      (res.department_breakdown || []).map((d) => ({
        label: d.department,
        value: d.total_students,
        display: `${d.placed_students}/${d.total_students}`,
        colorClass: d.placed_students > 0 ? "high" : "mid",
      }))
    );

    document.getElementById("skillsChart").innerHTML = renderBarChart(
      (res.top_demanded_skills || []).map((s) => ({
        label: s.skill,
        value: s.drives,
        display: `${s.drives}`,
      }))
    );

    document.getElementById("driveFunnelTable").innerHTML = (res.drive_funnel || []).length
      ? `<div class="table-wrap"><table>
          <thead><tr><th>Drive Title</th><th>Company</th><th>Status</th><th>Applicants</th><th>Shortlisted</th><th>Offers</th></tr></thead>
          <tbody>
            ${res.drive_funnel.map((d) => `<tr>
              <td><strong>${escapeHtml(d.title)}</strong></td>
              <td>${escapeHtml(d.company_name)}</td>
              <td>${statusBadge(d.status)}</td>
              <td class="tabular-nums">${d.applicants}</td>
              <td class="tabular-nums">${d.shortlisted}</td>
              <td class="tabular-nums"><strong>${d.selected}</strong></td>
            </tr>`).join("")}
          </tbody>
        </table></div>`
      : `<div class="empty-state"><p>No drives recorded yet.</p></div>`;
  }

  async function loadCompanies() {
    const res = await CPM_API.get("/api/admin/companies");
    const comps = res.companies || [];
    document.getElementById("adminCompaniesTable").innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>Company</th><th>Industry</th><th>Recruiter</th><th>Drives</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>
        ${comps.map((c) => `<tr>
          <td><strong>${escapeHtml(c.company_name)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(c.location || "")}</div></td>
          <td>${escapeHtml(c.industry)}</td>
          <td>${escapeHtml(c.recruiter_name)}<div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(c.recruiter_email)}</div></td>
          <td>${c.drive_count}</td>
          <td>${statusBadge(c.approval_status)}</td>
          <td style="white-space:nowrap;">
            ${c.approval_status !== "approved" ? `<button class="btn btn-primary btn-sm" data-comp-act="${c.id}:approved">Approve</button>` : ""}
            ${c.approval_status !== "rejected" ? `<button class="btn btn-danger btn-sm" data-comp-act="${c.id}:rejected">Reject</button>` : ""}
          </td>
        </tr>`).join("")}
      </tbody>
    </table></div>`;

    document.querySelectorAll("[data-comp-act]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const [cid, status] = btn.dataset.compAct.split(":");
        try {
          const r = await CPM_API.patch(`/api/admin/companies/${cid}/approval`, { approval_status: status });
          toast(r.message, "success");
          loadCompanies();
          loadAnalytics();
        } catch (err) {
          toast(err.message, "error");
        }
      })
    );
  }

  async function loadDrives() {
    const res = await CPM_API.get("/api/jobs?per_page=100");
    const jobs = res.jobs || [];
    document.getElementById("adminDrivesTable").innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>Role</th><th>Company</th><th>Applicants</th><th>Deadline</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>
        ${jobs.map((j) => `<tr>
          <td><strong>${escapeHtml(j.title)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(j.compensation || "")}</div></td>
          <td>${escapeHtml(j.company_name)}</td>
          <td class="tabular-nums">${j.applicant_count || 0}</td>
          <td>${formatDate(j.application_deadline)}</td>
          <td>${statusBadge(j.status)}</td>
          <td style="white-space:nowrap;">
            ${j.status !== "published" ? `<button class="btn btn-primary btn-sm" data-job-st="${j.id}:published">Publish</button>` : `<button class="btn btn-outline btn-sm" data-job-st="${j.id}:closed">Close</button>`}
            <button class="btn btn-outline btn-sm" data-shortlist="${j.id}">Shortlist</button>
          </td>
        </tr>`).join("")}
      </tbody>
    </table></div>`;

    document.querySelectorAll("[data-job-st]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const [jid, status] = btn.dataset.jobSt.split(":");
        await CPM_API.patch(`/api/admin/jobs/${jid}/status`, { status });
        toast(`Drive updated to ${status}.`, "success");
        loadDrives();
        loadAnalytics();
      })
    );
    document.querySelectorAll("[data-shortlist]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const jid = Number(btn.dataset.shortlist);
        const ar = await CPM_API.get(`/api/jobs/${jid}/applicants`);
        openModal(
          `Shortlist Review — ${ar.job.title}`,
          `<p style="font-size:0.84rem;color:var(--text-muted);">${escapeHtml(ar.human_review_notice)}</p>` +
            ((ar.applicants || []).length
              ? ar.applicants
                  .map(
                    (a) => `<div class="check-item" style="align-items:center;">
                      <div>
                        <strong>${escapeHtml(a.student_name)}</strong> (${escapeHtml(a.department)}, CGPA ${a.cgpa.toFixed(2)})
                        <div style="font-size:0.8rem;color:var(--text-muted);">Similarity*: ${scorePill(a.similarity_score)} &bull; Current: ${escapeHtml(a.status)}</div>
                      </div>
                      <div style="display:flex;gap:0.35rem;">
                        <button class="btn btn-outline btn-sm" data-adm-app="${a.application_id}:shortlisted">Shortlist</button>
                        <button class="btn btn-primary btn-sm" data-adm-app="${a.application_id}:selected">Select</button>
                      </div>
                    </div>`
                  )
                  .join("")
              : `<div class="empty-state"><p>No applicants yet for this drive.</p></div>`)
        );
        document.querySelectorAll("[data-adm-app]").forEach((b) =>
          b.addEventListener("click", async () => {
            const [aid, st] = b.dataset.admApp.split(":");
            await CPM_API.patch(`/api/applications/${aid}/status`, { status: st, note: `Confirmed by placement officer (${st})` });
            toast(`Candidate marked ${st}.`, "success");
            loadAnalytics();
          })
        );
      })
    );
  }

  async function loadStudents() {
    const res = await CPM_API.get("/api/admin/students");
    const list = res.students || [];
    document.getElementById("adminStudentsTable").innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>Name</th><th>USN</th><th>Branch</th><th>Batch</th><th>CGPA</th><th>Backlogs</th><th>Skills</th><th>Apps / Offers</th></tr></thead>
      <tbody>
        ${list.map((s) => `<tr>
          <td><strong>${escapeHtml(s.name)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(s.email)}</div></td>
          <td>${escapeHtml(s.usn || "—")}</td>
          <td>${escapeHtml(s.department || "—")}</td>
          <td>${escapeHtml(s.batch_year || "—")}</td>
          <td class="tabular-nums">${Number(s.cgpa || 0).toFixed(2)}</td>
          <td>${s.backlog_count}</td>
          <td>${s.skill_count}</td>
          <td>${s.applications} / <strong>${s.offers}</strong></td>
        </tr>`).join("")}
      </tbody>
    </table></div>`;
  }

  async function loadAudit() {
    const res = await CPM_API.get("/api/admin/audit-events");
    const events = res.events || [];
    document.getElementById("adminAuditTable").innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Target</th><th>Details</th></tr></thead>
      <tbody>
        ${events.map((e) => `<tr>
          <td style="white-space:nowrap;">${formatDate(e.timestamp)}</td>
          <td>${escapeHtml(e.actor_name || "System")} <small style="color:var(--text-muted);">(${escapeHtml(e.actor_role || "sys")})</small></td>
          <td><span class="badge badge-info">${escapeHtml(e.action)}</span></td>
          <td>${escapeHtml(e.target_type)} #${escapeHtml(e.target_id || "")}</td>
          <td style="font-size:0.8rem;color:var(--text-secondary);max-width:260px;">${escapeHtml(JSON.stringify(e.details || {}))}</td>
        </tr>`).join("")}
      </tbody>
    </table></div>`;
  }

  // Initial load is triggered by setupSidebarNavigation('dashboard', ...)
})();
