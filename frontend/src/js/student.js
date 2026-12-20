/* Student Portal Logic */

(async function () {
  const user = await CPM_AUTH.requireRole(["student"]);
  if (!user) return;

  const { escapeHtml, statusBadge, scorePill, formatDate, toast, openModal, closeModal } = CPM_UI;
  document.getElementById("sidebarUserName").textContent = user.name;
  document.getElementById("sidebarUserEmail").textContent = user.email;

  let student = null;
  let allDrives = [];
  let readinessData = null;

  const nav = CPM_UI.setupSidebarNavigation("dashboard", (view) => {
    if (view === "drives") loadDrives();
    if (view === "applications") loadApplications();
    if (view === "insights") loadInsights();
    if (view === "notifications") loadNotifications();
  });

  document.getElementById("dashViewAllDrives").addEventListener("click", () => nav.activate("drives"));
  document.getElementById("dashViewInsights").addEventListener("click", () => nav.activate("insights"));

  async function refreshAll() {
    await Promise.all([loadProfile(), loadDrives(), loadInsights(), loadNotifications()]);
    renderDashboard();
  }

  async function loadProfile() {
    const res = await CPM_API.get("/api/students/me");
    student = res.student;
    document.getElementById("topbarMeta").textContent = student.usn ? `${student.usn} • ${student.department || "Unset"} • CGPA ${student.cgpa.toFixed(2)}` : `${student.department || "Complete your profile"}`;
    populateProfileForm();
    renderResumeAnalysis();
  }

  function populateProfileForm() {
    if (!student) return;
    document.getElementById("pfName").value = student.name || "";
    document.getElementById("pfUsn").value = student.usn || "";
    document.getElementById("pfDept").value = student.department || "";
    document.getElementById("pfBatch").value = student.batch_year || "";
    document.getElementById("pfCgpa").value = student.cgpa || "";
    document.getElementById("pfBacklogs").value = student.backlog_count ?? 0;
    document.getElementById("pfPhone").value = student.phone || "";
    document.getElementById("pfPct").value = student.percentage ?? "";
    document.getElementById("pfBio").value = student.bio || "";

    const skWrap = document.getElementById("skillsChipContainer");
    if (!student.skills.length) {
      skWrap.innerHTML = `<p style="color:var(--text-muted);margin:0;">No skills added yet. Add skills manually or extract them from your resume.</p>`;
    } else {
      skWrap.innerHTML = student.skills
        .map(
          (sk) => `<span class="chip">${escapeHtml(sk.skill_name)} <small style="opacity:0.65;">(${escapeHtml(sk.proficiency[0])})</small>
            <button type="button" class="chip-remove" data-skill-id="${sk.id}" aria-label="Remove ${escapeHtml(sk.skill_name)}">&times;</button></span>`
        )
        .join("");
      skWrap.querySelectorAll(".chip-remove").forEach((btn) =>
        btn.addEventListener("click", async () => {
          try {
            const res = await CPM_API.del(`/api/students/me/skills/${btn.dataset.skillId}`);
            student = res.student;
            populateProfileForm();
            toast("Skill removed.", "info");
          } catch (err) {
            toast(err.message, "error");
          }
        })
      );
    }

    const projWrap = document.getElementById("projectsList");
    projWrap.innerHTML = student.projects.length
      ? student.projects
          .map(
            (p, idx) => `<div class="check-item" style="flex-direction:column;gap:0.2rem;">
              <div style="display:flex;width:100%;justify-content:space-between;align-items:center;">
                <strong>${escapeHtml(p.title)}</strong>
                <button class="btn-ghost btn-sm" data-del-proj="${idx}" style="color:var(--danger-text);padding:0.15rem 0.45rem;">Remove</button>
              </div>
              <small style="color:var(--teal);font-weight:600;">${escapeHtml(p.tech || "")}</small>
              <span style="font-size:0.86rem;color:var(--text-secondary);">${escapeHtml(p.summary || "")}</span>
            </div>`
          )
          .join("")
      : `<p style="color:var(--text-muted);font-size:0.9rem;">No projects listed yet.</p>`;
    projWrap.querySelectorAll("[data-del-proj]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const next = student.projects.filter((_, i) => i !== Number(btn.dataset.delProj));
        await saveExtras({ projects: next });
      })
    );

    const expWrap = document.getElementById("expList");
    const items = [
      ...student.internships.map((it, i) => ({ type: "internship", idx: i, title: `${it.role} — ${it.company}`, meta: it.duration, summary: it.summary })),
      ...student.certifications.map((c, i) => ({ type: "cert", idx: i, title: c.title, meta: `${c.issuer || ""} ${c.year ? `(${c.year})` : ""}`, summary: "" })),
    ];
    expWrap.innerHTML = items.length
      ? items
          .map(
            (it) => `<div class="check-item" style="flex-direction:column;gap:0.2rem;">
              <div style="display:flex;width:100%;justify-content:space-between;align-items:center;">
                <span><span class="badge badge-${it.type === "internship" ? "info" : "parsed"}" style="margin-right:0.4rem;">${it.type}</span><strong>${escapeHtml(it.title)}</strong></span>
                <button class="btn-ghost btn-sm" data-del-exp="${it.type}:${it.idx}" style="color:var(--danger-text);padding:0.15rem 0.45rem;">Remove</button>
              </div>
              <small style="color:var(--text-muted);">${escapeHtml(it.meta || "")}</small>
              ${it.summary ? `<span style="font-size:0.86rem;color:var(--text-secondary);">${escapeHtml(it.summary)}</span>` : ""}
            </div>`
          )
          .join("")
      : `<p style="color:var(--text-muted);font-size:0.9rem;">No internships or certifications added yet.</p>`;
    expWrap.querySelectorAll("[data-del-exp]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const [type, idxStr] = btn.dataset.delExp.split(":");
        const idx = Number(idxStr);
        if (type === "internship") {
          await saveExtras({ internships: student.internships.filter((_, i) => i !== idx) });
        } else {
          await saveExtras({ certifications: student.certifications.filter((_, i) => i !== idx) });
        }
      })
    );
  }

  async function saveExtras(patch) {
    try {
      const res = await CPM_API.put("/api/students/me", {
        ...student,
        ...patch,
      });
      student = res.student;
      populateProfileForm();
      toast("Profile updated.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  document.getElementById("profileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await CPM_API.put("/api/students/me", {
        name: document.getElementById("pfName").value.trim(),
        usn: document.getElementById("pfUsn").value.trim(),
        department: document.getElementById("pfDept").value,
        batch_year: document.getElementById("pfBatch").value,
        cgpa: document.getElementById("pfCgpa").value,
        backlog_count: document.getElementById("pfBacklogs").value,
        phone: document.getElementById("pfPhone").value.trim(),
        percentage: document.getElementById("pfPct").value,
        bio: document.getElementById("pfBio").value.trim(),
      });
      student = res.student;
      document.getElementById("sidebarUserName").textContent = student.name;
      populateProfileForm();
      toast("Profile saved successfully!", "success");
      loadDrives();
      loadInsights();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("addSkillForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("newSkillInput");
    const raw = input.value.trim();
    if (!raw) return;
    try {
      const res = await CPM_API.post("/api/students/me/skills", {
        skills: raw,
        proficiency: document.getElementById("newSkillProf").value,
      });
      student = res.student;
      input.value = "";
      populateProfileForm();
      toast(`Added ${res.added.length} skill(s).`, "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("addProjectBtn").addEventListener("click", () => {
    openModal(
      "Add Project",
      `<div class="form-group"><label>Project title</label><input id="mpTitle" placeholder="e.g., Smart Placement Portal" /></div>
       <div class="form-group"><label>Technologies used</label><input id="mpTech" placeholder="Python, Flask, SQLite" /></div>
       <div class="form-group"><label>Summary &amp; outcome</label><textarea id="mpSum" placeholder="Briefly describe what you built and achieved…"></textarea></div>`,
      `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Cancel</button>
       <button class="btn btn-primary btn-sm" id="mpSaveBtn">Add Project</button>`
    );
    document.getElementById("mpSaveBtn").addEventListener("click", async () => {
      const title = document.getElementById("mpTitle").value.trim();
      if (!title) return toast("Project title is required.", "error");
      await saveExtras({ projects: [...student.projects, { title, tech: document.getElementById("mpTech").value.trim(), summary: document.getElementById("mpSum").value.trim() }] });
      closeModal();
    });
  });

  document.getElementById("addInternshipBtn").addEventListener("click", () => {
    openModal(
      "Add Internship",
      `<div class="form-group"><label>Company</label><input id="miComp" placeholder="e.g., CivicGrid Labs" /></div>
       <div class="form-group"><label>Role</label><input id="miRole" placeholder="Software Engineering Intern" /></div>
       <div class="form-group"><label>Duration</label><input id="miDur" placeholder="May – Jul 2026" /></div>
       <div class="form-group"><label>Key contribution</label><textarea id="miSum"></textarea></div>`,
      `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Cancel</button>
       <button class="btn btn-primary btn-sm" id="miSaveBtn">Add Internship</button>`
    );
    document.getElementById("miSaveBtn").addEventListener("click", async () => {
      const company = document.getElementById("miComp").value.trim();
      const role = document.getElementById("miRole").value.trim();
      if (!company || !role) return toast("Company and role are required.", "error");
      await saveExtras({ internships: [...student.internships, { company, role, duration: document.getElementById("miDur").value.trim(), summary: document.getElementById("miSum").value.trim() }] });
      closeModal();
    });
  });

  document.getElementById("addCertBtn").addEventListener("click", () => {
    openModal(
      "Add Certification",
      `<div class="form-group"><label>Certification title</label><input id="mcTitle" placeholder="AWS Cloud Practitioner" /></div>
       <div class="form-group"><label>Issuer</label><input id="mcIssuer" placeholder="Amazon Web Services" /></div>
       <div class="form-group"><label>Year</label><input id="mcYear" placeholder="2026" /></div>`,
      `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Cancel</button>
       <button class="btn btn-primary btn-sm" id="mcSaveBtn">Add Certification</button>`
    );
    document.getElementById("mcSaveBtn").addEventListener("click", async () => {
      const title = document.getElementById("mcTitle").value.trim();
      if (!title) return toast("Certification title is required.", "error");
      await saveExtras({ certifications: [...student.certifications, { title, issuer: document.getElementById("mcIssuer").value.trim(), year: document.getElementById("mcYear").value.trim() }] });
      closeModal();
    });
  });

  // Resume Upload & Analysis
  const dropzone = document.getElementById("resumeDropzone");
  const fileInput = document.getElementById("resumeFileInput");
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } });
  dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length) uploadResume(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) uploadResume(fileInput.files[0]);
  });

  async function uploadResume(file) {
    const statusBox = document.getElementById("resumeUploadStatus");
    statusBox.innerHTML = `<div class="alert alert-info">Uploading and extracting skills from <strong>${escapeHtml(file.name)}</strong>…</div>`;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await CPM_API.upload("/api/resumes", fd);
      student = res.student;
      statusBox.innerHTML = `<div class="alert alert-success">Uploaded <strong>${escapeHtml(res.resume.original_filename)}</strong> — Status: ${escapeHtml(res.resume.processing_status)}.</div>`;
      renderResumeAnalysis();
      toast("Resume analyzed! Review extracted skills below.", "success");
    } catch (err) {
      statusBox.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
      toast(err.message, "error");
    }
  }

  function renderResumeAnalysis() {
    const box = document.getElementById("resumeAnalysisBody");
    const r = student && student.active_resume;
    if (!r) {
      box.innerHTML = `<div class="empty-state"><h4>No resume uploaded yet</h4><p>Upload a PDF, DOCX, or TXT file above to extract skills and unlock richer job matching.</p></div>`;
      return;
    }
    const existingSet = new Set((student.skill_names || []).map((s) => s.toLowerCase()));
    const newSkills = (r.extracted_skills || []).filter((s) => !existingSet.has(s.toLowerCase()));
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:1rem;margin-bottom:1rem;padding-bottom:1rem;border-bottom:1px solid var(--border);">
        <div>
          <strong style="font-size:1rem;color:var(--forest);">${escapeHtml(r.original_filename)}</strong>
          <div style="font-size:0.83rem;color:var(--text-muted);margin-top:0.2rem;">
            ${escapeHtml(r.file_type.toUpperCase())} &bull; ${(r.file_size_bytes / 1024).toFixed(1)} KB &bull; Uploaded ${formatDate(r.upload_time)} &bull; Parser: ${escapeHtml(r.parser_version || "v1.2")}
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:0.5rem;">
          ${statusBadge(r.processing_status)}
          <a class="btn btn-outline btn-sm" href="/api/resumes/${r.id}/download">Download</a>
        </div>
      </div>
      ${(r.parse_warnings || []).length ? `<div class="alert alert-warning">${r.parse_warnings.map(escapeHtml).join("<br/>")}</div>` : ""}
      <div style="margin-bottom:1rem;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.6rem;flex-wrap:wrap;gap:0.5rem;">
          <h3 style="font-size:0.96rem;margin:0;">Extracted Skills (${(r.extracted_skills || []).length})</h3>
          ${newSkills.length ? `<button class="btn btn-primary btn-sm" id="addExtractedBtn">Add ${newSkills.length} New Skill(s) to Profile</button>` : `<span class="badge badge-parsed">All extracted skills synced</span>`}
        </div>
        <div class="chip-list">
          ${(r.extracted_skills || []).length
            ? r.extracted_skills.map((s) => `<span class="chip ${existingSet.has(s.toLowerCase()) ? "chip-match" : ""}">${escapeHtml(s)}</span>`).join("")
            : `<p style="color:var(--text-muted);font-size:0.88rem;">No skills detected automatically. Add them manually on your Profile tab.</p>`}
        </div>
      </div>
      ${r.text_preview ? `<div><h3 style="font-size:0.94rem;">Extracted Text Preview</h3><pre style="white-space:pre-wrap;background:var(--mint-soft);padding:0.9rem;border-radius:8px;border:1px solid var(--border);font-size:0.82rem;max-height:200px;overflow:auto;">${escapeHtml(r.text_preview)}${r.text_length > 600 ? "…" : ""}</pre></div>` : ""}
    `;
    const syncBtn = document.getElementById("addExtractedBtn");
    if (syncBtn) {
      syncBtn.addEventListener("click", async () => {
        try {
          const res = await CPM_API.post("/api/students/me/skills", { skills: newSkills, source: "resume_extracted" });
          student = res.student;
          populateProfileForm();
          renderResumeAnalysis();
          toast(`Added ${res.added.length} skill(s) to your profile.`, "success");
        } catch (err) {
          toast(err.message, "error");
        }
      });
    }
  }

  document.getElementById("reanalyzeBtn").addEventListener("click", async () => {
    try {
      await CPM_API.post("/api/ai/resume-analysis", {});
      await loadProfile();
      toast("Resume analysis refreshed.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Drives
  async function loadDrives() {
    const search = document.getElementById("driveSearch").value.trim();
    const roleType = document.getElementById("driveRoleFilter").value;
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (roleType) params.set("role_type", roleType);
    const res = await CPM_API.get(`/api/jobs?${params.toString()}`);
    allDrives = res.jobs || [];
    renderDrives();
  }

  function renderDrives() {
    const grid = document.getElementById("drivesGrid");
    const eligOnly = document.getElementById("driveEligFilter").value === "eligible";
    const list = eligOnly ? allDrives.filter((j) => j.eligibility && j.eligibility.eligible) : allDrives;
    if (!list.length) {
      grid.innerHTML = `<div class="card empty-state" style="grid-column:1/-1;"><h4>No matching placement drives</h4><p>Try clearing search filters or updating your academic profile.</p></div>`;
      return;
    }
    grid.innerHTML = list
      .map((j) => {
        const elig = j.eligibility || { eligible: false, reasons: [] };
        const match = j.match_preview || { similarity_score: 0, matched_skills: [], missing_skills: [] };
        const applied = j.application_status && j.application_status !== "withdrawn";
        return `<article class="drive-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
            <div>
              <div class="drive-company">${escapeHtml(j.company_name)}</div>
              <h3 style="font-size:1.08rem;margin:0.15rem 0 0;">${escapeHtml(j.title)}</h3>
            </div>
            ${applied ? statusBadge(j.application_status) : statusBadge(elig.eligible ? "eligible" : "ineligible")}
          </div>
          <div class="drive-meta">
            <span>${escapeHtml(j.location)}</span>
            <span>&bull; ${escapeHtml(j.role_type)}</span>
            <span>&bull; ${escapeHtml(j.compensation || "TBD")}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--text-secondary);">
            Min CGPA: <strong>${Number(j.eligibility_rules?.min_cgpa ?? 0).toFixed(1)}</strong> &bull;
            Max Backlogs: <strong>${j.eligibility_rules?.max_backlogs ?? "—"}</strong> &bull;
            Deadline: <strong>${formatDate(j.application_deadline)}</strong>
          </div>
          <div class="chip-list">
            ${(j.required_skills || []).slice(0, 5).map((s) => `<span class="chip">${escapeHtml(s)}</span>`).join("")}
          </div>
          ${!applied && !elig.eligible && elig.reasons.length ? `<div style="font-size:0.8rem;color:var(--danger-text);background:var(--danger-bg);padding:0.45rem 0.65rem;border-radius:6px;">${escapeHtml(elig.reasons[0])}</div>` : ""}
          <div class="drive-footer">
            <div style="font-size:0.78rem;color:var(--text-muted);">
              Similarity: ${scorePill(match.similarity_score)}
            </div>
            <div style="display:flex;gap:0.45rem;">
              <button class="btn btn-outline btn-sm" data-view-job="${j.id}">Details</button>
              ${applied ? `<span class="badge badge-info">Applied</span>` : `<button class="btn btn-primary btn-sm" data-apply-job="${j.id}" ${elig.eligible ? "" : "disabled"}>Apply</button>`}
            </div>
          </div>
        </article>`;
      })
      .join("");

    grid.querySelectorAll("[data-view-job]").forEach((btn) =>
      btn.addEventListener("click", () => showDriveDetail(Number(btn.dataset.viewJob)))
    );
    grid.querySelectorAll("[data-apply-job]").forEach((btn) =>
      btn.addEventListener("click", () => applyToDrive(Number(btn.dataset.applyJob)))
    );
  }

  function showDriveDetail(jobId) {
    const j = allDrives.find((x) => x.id === jobId);
    if (!j) return;
    const elig = j.eligibility || { checks: [], eligible: false };
    const m = j.match_preview || { similarity_score: 0, matched_skills: [], missing_skills: [] };
    openModal(
      `${j.title} — ${j.company_name}`,
      `<p>${escapeHtml(j.description)}</p>
       <div class="alert alert-info" style="font-size:0.83rem;"><strong>Similarity Estimate: ${Number(m.similarity_score).toFixed(1)}%</strong> (${escapeHtml(m.alignment_band || "")}) — Similarity measure only, not a hiring probability.</div>
       <h4 style="font-size:0.94rem;">Skill Comparison</h4>
       <div class="chip-list" style="margin-bottom:1rem;">
         ${(m.matched_skills || []).map((s) => `<span class="chip chip-match">✓ ${escapeHtml(s)}</span>`).join("")}
         ${(m.missing_skills || []).map((s) => `<span class="chip chip-missing">Missing: ${escapeHtml(s)}</span>`).join("")}
       </div>
       <h4 style="font-size:0.94rem;">Eligibility Rule Check</h4>
       ${(elig.checks || []).map((c) => `<div class="check-item" style="padding:0.45rem 0;"><span>${escapeHtml(c.rule)}</span><span class="badge badge-${c.passed ? "eligible" : "ineligible"}">${c.passed ? "Passed" : "Failed"}</span></div>`).join("")}
       <h4 style="font-size:0.94rem;margin-top:1rem;">Selection Stages</h4>
       <div class="chip-list">${(j.selection_stages || []).map((st, idx) => `<span class="chip">${idx + 1}. ${escapeHtml(st)}</span>`).join("")}</div>`,
      `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Close</button>
       ${j.application_status && j.application_status !== "withdrawn" ? statusBadge(j.application_status) : `<button class="btn btn-primary btn-sm" id="modalApplyBtn" ${elig.eligible ? "" : "disabled"}>Apply Now</button>`}`
    );
    const applyBtn = document.getElementById("modalApplyBtn");
    if (applyBtn) applyBtn.addEventListener("click", async () => { closeModal(); await applyToDrive(j.id); });
  }

  async function applyToDrive(jobId) {
    try {
      const res = await CPM_API.post(`/api/jobs/${jobId}/apply`, {});
      toast(res.message, "success");
      await loadDrives();
      await loadNotifications();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  document.getElementById("driveSearch").addEventListener("input", () => {
    clearTimeout(window._dTimer);
    window._dTimer = setTimeout(loadDrives, 250);
  });
  document.getElementById("driveRoleFilter").addEventListener("change", loadDrives);
  document.getElementById("driveEligFilter").addEventListener("change", renderDrives);

  // Applications
  async function loadApplications() {
    const res = await CPM_API.get("/api/applications/me");
    const apps = res.applications || [];
    const wrap = document.getElementById("applicationsTableWrap");
    if (!apps.length) {
      wrap.innerHTML = `<div class="empty-state"><h4>No applications yet</h4><p>Browse Placement Drives to apply to roles where you meet the eligibility rules.</p></div>`;
      return;
    }
    wrap.innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>Role</th><th>Company</th><th>Applied</th><th>Similarity*</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>
        ${apps
          .map(
            (a) => `<tr>
              <td><strong>${escapeHtml(a.job_title)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(a.location)}</div></td>
              <td>${escapeHtml(a.company_name)}</td>
              <td>${formatDate(a.applied_at)}</td>
              <td>${scorePill(a.similarity_score)}</td>
              <td>${statusBadge(a.status)}</td>
              <td>
                <button class="btn btn-outline btn-sm" data-hist="${a.id}">Timeline</button>
                ${!["selected", "withdrawn"].includes(a.status) ? `<button class="btn btn-ghost btn-sm" data-withdraw="${a.id}" style="color:var(--danger-text);">Withdraw</button>` : ""}
              </td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table></div>
    <p style="font-size:0.78rem;color:var(--text-muted);margin:0.65rem 0 0;">* Similarity measure is a decision-support indicator, not a hiring probability.</p>`;

    wrap.querySelectorAll("[data-hist]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const app = apps.find((x) => x.id === Number(btn.dataset.hist));
        openModal(
          `Application Timeline — ${app.job_title}`,
          (app.history || [])
            .map((h) => `<div class="check-item"><div><strong>${escapeHtml(CPM_UI.formatLabel(h.new_status))}</strong><div style="font-size:0.83rem;color:var(--text-secondary);">${escapeHtml(h.note || "")}</div></div><small style="color:var(--text-muted);">${formatDate(h.changed_at)}</small></div>`)
            .join("") || `<p>No status history recorded.</p>`
        );
      })
    );
    wrap.querySelectorAll("[data-withdraw]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Withdraw this application?")) return;
        try {
          await CPM_API.post(`/api/applications/${btn.dataset.withdraw}/withdraw`, {});
          toast("Application withdrawn.", "info");
          loadApplications();
          loadDrives();
        } catch (err) {
          toast(err.message, "error");
        }
      })
    );
  }

  // Insights
  async function loadInsights() {
    const [rRes, gRes, cRes] = await Promise.all([
      CPM_API.get("/api/ai/readiness"),
      CPM_API.get("/api/ai/skill-gap"),
      CPM_API.get("/api/ai/career-plan"),
    ]);
    readinessData = rRes.readiness;
    const gap = gRes.skill_gap;
    const careerPlan = cRes.career_plan;

    document.getElementById("fullReadinessBody").innerHTML = `
      <div style="display:flex;align-items:baseline;justify-content:space-between;margin-bottom:0.5rem;">
        <span style="font-family:var(--font-display);font-size:2rem;font-weight:800;color:var(--forest);">${readinessData.readiness_score}%</span>
        <span class="badge badge-info">${escapeHtml(readinessData.readiness_category)}</span>
      </div>
      <div class="progress-track" style="margin-bottom:0.85rem;"><div class="progress-fill ${readinessData.readiness_score >= 75 ? "high" : "mid"}" style="width:${readinessData.readiness_score}%"></div></div>
      <p style="font-size:0.82rem;color:var(--text-muted);">${escapeHtml(readinessData.limitations)}</p>
      ${(readinessData.checks || [])
        .map(
          (c) => `<div class="check-item">
            <div style="display:flex;gap:0.75rem;align-items:flex-start;">
              <span class="check-mark ${c.met ? "check-pass" : "check-miss"}">${c.met ? "✓" : "!"}</span>
              <div><strong>${escapeHtml(c.criterion)}</strong><div style="font-size:0.81rem;color:var(--text-muted);">${escapeHtml(c.met ? `Current: ${c.current}` : c.tip)}</div></div>
            </div>
            <span style="font-size:0.8rem;font-weight:700;color:var(--text-muted);">${c.weight} pts</span>
          </div>`
        )
        .join("")}
    `;

    document.getElementById("careerPlanBody").innerHTML = `
      <p style="font-size:0.88rem;margin-bottom:0.9rem;">${escapeHtml(careerPlan.summary)}</p>
      ${careerPlan.positioning.length ? `<div class="chip-list" style="margin-bottom:1rem;">${careerPlan.positioning.map((skill) => `<span class="chip chip-match">${escapeHtml(skill)}</span>`).join("")}</div>` : ""}
      <div class="plan-grid">
        ${careerPlan.phases.map((phase) => `
          <article class="plan-phase">
            <h3>${escapeHtml(phase.period)}</h3>
            <p style="font-size:0.82rem;margin-bottom:0.5rem;">${escapeHtml(phase.objective)}</p>
            <ul>
              ${phase.actions.map((action) => `<li><strong>${escapeHtml(action.action)}</strong><br><span>${escapeHtml(action.output)}</span></li>`).join("")}
            </ul>
          </article>`).join("")}
      </div>`;

    document.getElementById("skillGapBody").innerHTML = gap.skill_gaps.length
      ? `<p style="font-size:0.88rem;">${escapeHtml(gap.summary)}</p>` +
        gap.skill_gaps
          .slice(0, 7)
          .map(
            (g) => `<div class="check-item" style="flex-direction:column;gap:0.25rem;">
              <div style="display:flex;width:100%;justify-content:space-between;align-items:center;">
                <strong>${escapeHtml(g.skill)}</strong>
                <span class="badge badge-${g.priority === "High" ? "pending" : "info"}">${escapeHtml(g.priority)} &bull; ${g.demand_count} drive(s)</span>
              </div>
              <span style="font-size:0.84rem;color:var(--text-secondary);">${escapeHtml(g.learning_focus)}</span>
              <small style="color:var(--text-muted);">Practice: ${escapeHtml(g.recommended_practice)} (${escapeHtml(g.estimated_effort)})</small>
            </div>`
          )
          .join("")
      : `<div class="empty-state"><h4>Strong coverage!</h4><p>${escapeHtml(gap.summary)}</p></div>`;
  }

  // Notifications
  async function loadNotifications() {
    const res = await CPM_API.get("/api/notifications");
    const badge = document.getElementById("notifBadge");
    if (res.unread_count > 0) {
      badge.textContent = res.unread_count;
      badge.style.display = "inline-block";
    } else {
      badge.style.display = "none";
    }
    const list = document.getElementById("notificationsList");
    list.innerHTML = (res.notifications || []).length
      ? res.notifications
          .map(
            (n) => `<div class="notif-item ${n.read_at ? "" : "unread"}">
              <div>
                <strong style="color:var(--forest);">${escapeHtml(n.title)}</strong>
                <p style="margin:0.2rem 0 0;font-size:0.88rem;">${escapeHtml(n.message)}</p>
                <small style="color:var(--text-muted);">${formatDate(n.created_at)}</small>
              </div>
              ${n.read_at ? `<span class="badge badge-draft">Read</span>` : `<button class="btn btn-outline btn-sm" data-read-id="${n.id}">Mark read</button>`}
            </div>`
          )
          .join("")
      : `<div class="empty-state"><h4>No notifications</h4><p>You're all caught up.</p></div>`;

    list.querySelectorAll("[data-read-id]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await CPM_API.patch(`/api/notifications/${btn.dataset.readId}/read`, {});
        loadNotifications();
      })
    );
  }

  document.getElementById("markAllReadBtn").addEventListener("click", async () => {
    await CPM_API.post("/api/notifications/read-all", {});
    loadNotifications();
    toast("All notifications marked read.", "success");
  });

  function renderDashboard() {
    const eligibleCount = allDrives.filter((j) => j.eligibility && j.eligibility.eligible).length;
    const appliedCount = allDrives.filter((j) => j.application_status && j.application_status !== "withdrawn").length;
    document.getElementById("stuKpis").innerHTML = `
      <div class="kpi-card accent"><div class="kpi-label">Readiness Indicator</div><div class="kpi-value">${readinessData ? readinessData.readiness_score : 0}%</div><div class="kpi-meta">${escapeHtml(readinessData ? readinessData.readiness_category : "Checklist")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Profile Completion</div><div class="kpi-value">${student ? student.profile_completion : 0}%</div><div class="kpi-meta">${student ? student.skill_names.length : 0} verified skills</div></div>
      <div class="kpi-card"><div class="kpi-label">Eligible Drives</div><div class="kpi-value">${eligibleCount}</div><div class="kpi-meta">of ${allDrives.length} active drives</div></div>
      <div class="kpi-card"><div class="kpi-label">Applications</div><div class="kpi-value">${appliedCount}</div><div class="kpi-meta">active submissions</div></div>
    `;

    const dashDrives = document.getElementById("dashDrivesList");
    const topDrives = allDrives.slice(0, 3);
    dashDrives.innerHTML = topDrives.length
      ? topDrives
          .map(
            (j) => `<div class="check-item">
              <div>
                <strong>${escapeHtml(j.title)}</strong>
                <div style="font-size:0.83rem;color:var(--text-muted);">${escapeHtml(j.company_name)} &bull; Deadline ${formatDate(j.application_deadline)}</div>
              </div>
              <div style="display:flex;align-items:center;gap:0.45rem;">
                ${scorePill(j.match_preview?.similarity_score)}
                ${statusBadge(j.application_status || (j.eligibility?.eligible ? "eligible" : "ineligible"))}
              </div>
            </div>`
          )
          .join("")
      : `<div class="empty-state"><p>No published drives available right now.</p></div>`;

    const dashR = document.getElementById("dashReadinessBox");
    if (readinessData) {
      dashR.innerHTML = `
        <div class="progress-track" style="margin-bottom:1rem;"><div class="progress-fill high" style="width:${readinessData.readiness_score}%"></div></div>
        ${(readinessData.next_actions || []).length
          ? `<p style="font-size:0.86rem;font-weight:600;color:var(--forest);margin-bottom:0.45rem;">Recommended next steps:</p>
             <ul style="padding-left:1.2rem;margin:0;font-size:0.88rem;color:var(--text-secondary);">
               ${readinessData.next_actions.map((a) => `<li style="margin-bottom:0.4rem;">${escapeHtml(a)}</li>`).join("")}
             </ul>`
          : `<div class="alert alert-success" style="margin:0;">All checklist items are complete! Keep refining your projects and interview practice.</div>`}
      `;
    }
  }

  await refreshAll();
})();
