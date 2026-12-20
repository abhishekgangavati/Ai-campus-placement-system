/* Faculty Mentor Portal Logic */

(async function () {
  const user = await CPM_AUTH.requireRole(["mentor", "admin"]);
  if (!user) return;

  const { escapeHtml, scorePill, toast, openModal, closeModal } = CPM_UI;
  document.getElementById("sidebarUserName").textContent = user.name;
  document.getElementById("sidebarUserEmail").textContent = user.email;

  let students = [];
  CPM_UI.setupSidebarNavigation("overview");

  async function loadOverview() {
    const dept = document.getElementById("mentorDeptFilter").value;
    const res = await CPM_API.get(`/api/mentor/overview${dept ? `?department=${encodeURIComponent(dept)}` : ""}`);
    students = res.students || [];
    const s = res.summary;

    document.getElementById("mentorKpis").innerHTML = `
      <div class="kpi-card accent"><div class="kpi-label">Total Students</div><div class="kpi-value">${s.total_students}</div><div class="kpi-meta">${dept || "All departments"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Well Prepared</div><div class="kpi-value">${s.ready_students}</div><div class="kpi-meta">checklist ≥ 70%</div></div>
      <div class="kpi-card"><div class="kpi-label">Needs Support</div><div class="kpi-value">${s.needs_support}</div><div class="kpi-meta">checklist &lt; 55%</div></div>
      <div class="kpi-card"><div class="kpi-label">With Offers</div><div class="kpi-value">${students.filter((x) => x.offers_count > 0).length}</div><div class="kpi-meta">confirmed selections</div></div>
    `;

    const table = document.getElementById("mentorStudentsTable");
    table.innerHTML = students.length
      ? `<div class="table-wrap"><table>
          <thead><tr><th>Student</th><th>Branch / Batch</th><th>CGPA / BL</th><th>Skills</th><th>Readiness*</th><th>Applications</th><th>Offers</th><th>Action</th></tr></thead>
          <tbody>
            ${students.map((st) => `<tr>
              <td><strong>${escapeHtml(st.name)}</strong><div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(st.usn)}</div></td>
              <td>${escapeHtml(st.department)} &bull; ${escapeHtml(st.batch_year || "—")}</td>
              <td class="tabular-nums">${st.cgpa.toFixed(2)} / ${st.backlog_count}</td>
              <td>${st.skill_count}</td>
              <td>${scorePill(st.readiness_score)}<div style="font-size:0.73rem;color:var(--text-muted);">${escapeHtml(st.readiness_category)}</div></td>
              <td>${st.application_count} (${st.shortlisted_count} shortlisted)</td>
              <td><strong>${st.offers_count}</strong></td>
              <td><button class="btn btn-primary btn-sm" data-note-for="${st.student_id}">Send Guidance</button></td>
            </tr>`).join("")}
          </tbody>
        </table></div>
        <p style="font-size:0.78rem;color:var(--text-muted);margin:0.65rem 0 0;">* Transparent checklist indicator — not an ML probability.</p>`
      : `<div class="empty-state"><p>No students found for this filter.</p></div>`;

    const support = students.filter((st) => st.readiness_score < 55 || st.backlog_count > 0);
    document.getElementById("mentorSupportList").innerHTML = support.length
      ? support.map((st) => `<div class="check-item" style="align-items:center;">
          <div>
            <strong>${escapeHtml(st.name)} (${escapeHtml(st.department)})</strong>
            <div style="font-size:0.84rem;color:var(--text-muted);">CGPA ${st.cgpa.toFixed(2)} &bull; Active Backlogs: ${st.backlog_count} &bull; Skills: ${st.skill_count} &bull; Resume: ${st.has_resume ? "Uploaded" : "Missing"}</div>
            ${(st.recent_notes || []).length ? `<div style="font-size:0.8rem;color:var(--teal);margin-top:0.2rem;">Latest note: ${escapeHtml(st.recent_notes[0].note)}</div>` : ""}
          </div>
          <button class="btn btn-primary btn-sm" data-note-for="${st.student_id}">Add Note</button>
        </div>`).join("")
      : `<div class="empty-state"><h4>Great momentum!</h4><p>No students currently fall in the high-priority support queue.</p></div>`;

    document.querySelectorAll("[data-note-for]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const st = students.find((x) => x.student_id === Number(btn.dataset.noteFor));
        openModal(
          `Send Guidance to ${st.name}`,
          `<div class="form-group"><label>Focus area</label><input id="mnArea" value="Skill & Interview Preparation" /></div>
           <div class="form-group"><label>Guidance note</label><textarea id="mnText" placeholder="Share actionable recommendations for courses, projects, or practice…"></textarea></div>`,
          `<button class="btn btn-outline btn-sm" onclick="CPM_UI.closeModal()">Cancel</button>
           <button class="btn btn-primary btn-sm" id="mnSendBtn">Send Guidance</button>`
        );
        document.getElementById("mnSendBtn").addEventListener("click", async () => {
          try {
            await CPM_API.post(`/api/mentor/students/${st.student_id}/notes`, {
              focus_area: document.getElementById("mnArea").value.trim(),
              note: document.getElementById("mnText").value.trim(),
            });
            toast(`Guidance sent to ${st.name}.`, "success");
            closeModal();
            loadOverview();
          } catch (err) {
            toast(err.message, "error");
          }
        });
      })
    );
  }

  document.getElementById("mentorDeptFilter").addEventListener("change", loadOverview);
  await loadOverview();
})();
