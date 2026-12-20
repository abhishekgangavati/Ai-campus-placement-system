"""Placement Officer / Admin analytics, approvals, user/drive oversight, and CSV exports."""

from __future__ import annotations

import csv
import io
import json

from flask import Blueprint, Response, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.services.audit_service import log_audit_event
from app.services.notification_service import notify_user
from app.utils.errors import api_error
from app.utils.security import roles_required
from app.utils.validators import JOB_STATUSES

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/analytics")
@roles_required("admin")
def analytics():
    db = get_db()
    department = str(request.args.get("department", "")).strip()
    batch_year = str(request.args.get("batch_year", "")).strip()

    stu_conds = []
    stu_params: list = []
    if department:
        stu_conds.append("s.department = ?")
        stu_params.append(department)
    if batch_year.isdigit():
        stu_conds.append("s.batch_year = ?")
        stu_params.append(int(batch_year))
    stu_where = f"WHERE {' AND '.join(stu_conds)}" if stu_conds else ""

    total_students = db.execute(f"SELECT COUNT(*) AS cnt FROM students s {stu_where}", stu_params).fetchone()["cnt"]
    placed_students = db.execute(
        f"""
        SELECT COUNT(DISTINCT a.student_id) AS cnt
        FROM applications a JOIN students s ON s.id = a.student_id
        {stu_where + (' AND ' if stu_where else 'WHERE ')} a.status = 'selected'
        """,
        stu_params,
    ).fetchone()["cnt"]
    total_companies = db.execute("SELECT COUNT(*) AS cnt FROM companies").fetchone()["cnt"]
    pending_companies = db.execute("SELECT COUNT(*) AS cnt FROM companies WHERE approval_status = 'pending'").fetchone()["cnt"]
    active_drives = db.execute("SELECT COUNT(*) AS cnt FROM jobs WHERE status = 'published'").fetchone()["cnt"]
    pending_drives = db.execute("SELECT COUNT(*) AS cnt FROM jobs WHERE status = 'pending_approval'").fetchone()["cnt"]

    app_stats_rows = db.execute(
        f"""
        SELECT a.status, COUNT(*) AS cnt
        FROM applications a JOIN students s ON s.id = a.student_id
        {stu_where}
        GROUP BY a.status
        """,
        stu_params,
    ).fetchall()
    app_by_status = {r["status"]: r["cnt"] for r in app_stats_rows}
    total_applications = sum(v for k, v in app_by_status.items() if k != "withdrawn")
    shortlisted_count = app_by_status.get("shortlisted", 0)
    offers_count = app_by_status.get("selected", 0)

    # Department-wise breakdown
    dept_rows = db.execute(
        """
        SELECT COALESCE(NULLIF(s.department, ''), 'Unset') AS department,
               COUNT(DISTINCT s.id) AS total_students,
               COUNT(DISTINCT CASE WHEN a.status = 'shortlisted' THEN s.id END) AS shortlisted_students,
               COUNT(DISTINCT CASE WHEN a.status = 'selected' THEN s.id END) AS placed_students
        FROM students s
        LEFT JOIN applications a ON a.student_id = s.id
        GROUP BY COALESCE(NULLIF(s.department, ''), 'Unset')
        ORDER BY total_students DESC
        """
    ).fetchall()

    # Drive-wise applicant funnel
    drive_rows = db.execute(
        """
        SELECT j.id, j.title, c.company_name, j.status,
               COUNT(CASE WHEN a.status != 'withdrawn' THEN 1 END) AS applicants,
               COUNT(CASE WHEN a.status = 'shortlisted' THEN 1 END) AS shortlisted,
               COUNT(CASE WHEN a.status = 'selected' THEN 1 END) AS selected
        FROM jobs j
        JOIN companies c ON c.id = j.company_id
        LEFT JOIN applications a ON a.job_id = j.id
        GROUP BY j.id
        ORDER BY applicants DESC, j.id DESC
        LIMIT 8
        """
    ).fetchall()

    # Top in-demand skills vs student supply
    job_skills_rows = db.execute("SELECT required_skills_json FROM jobs WHERE status = 'published'").fetchall()
    demand: dict[str, int] = {}
    for r in job_skills_rows:
        for sk in json.loads(r["required_skills_json"] or "[]"):
            demand[sk] = demand.get(sk, 0) + 1
    top_skills = sorted(demand.items(), key=lambda x: -x[1])[:8]

    return jsonify(
        {
            "metric_definitions": {
                "placed_student": "Unique student with at least one application in 'selected' status (confirmed offer).",
                "active_drives": "Drives currently in 'published' status.",
            },
            "kpis": {
                "total_students": total_students,
                "placed_students": placed_students,
                "placement_rate": round((placed_students / total_students) * 100, 1) if total_students else 0.0,
                "total_companies": total_companies,
                "pending_companies": pending_companies,
                "active_drives": active_drives,
                "pending_drives": pending_drives,
                "total_applications": total_applications,
                "shortlisted_count": shortlisted_count,
                "offers_count": offers_count,
            },
            "applications_by_status": app_by_status,
            "department_breakdown": [dict(r) for r in dept_rows],
            "drive_funnel": [dict(r) for r in drive_rows],
            "top_demanded_skills": [{"skill": k, "drives": v} for k, v in top_skills],
        }
    )


@admin_bp.get("/students")
@roles_required("admin")
def list_students():
    db = get_db()
    rows = db.execute(
        """
        SELECT s.id, s.usn, s.department, s.batch_year, s.cgpa, s.backlog_count,
               u.name, u.email, u.status AS account_status,
               (SELECT COUNT(*) FROM student_skills sk WHERE sk.student_id = s.id) AS skill_count,
               (SELECT COUNT(*) FROM applications a WHERE a.student_id = s.id AND a.status != 'withdrawn') AS applications,
               (SELECT COUNT(*) FROM applications a WHERE a.student_id = s.id AND a.status = 'selected') AS offers
        FROM students s JOIN users u ON u.id = s.user_id
        ORDER BY s.department, u.name
        """
    ).fetchall()
    return jsonify({"students": [dict(r) for r in rows]})


@admin_bp.get("/companies")
@roles_required("admin")
def list_companies():
    db = get_db()
    rows = db.execute(
        """
        SELECT c.*, u.name AS recruiter_name, u.email AS recruiter_email,
               (SELECT COUNT(*) FROM jobs j WHERE j.company_id = c.id) AS drive_count
        FROM companies c JOIN users u ON u.id = c.recruiter_user_id
        ORDER BY CASE c.approval_status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, c.created_at DESC
        """
    ).fetchall()
    return jsonify({"companies": [dict(r) for r in rows]})


@admin_bp.patch("/companies/<int:company_id>/approval")
@roles_required("admin")
def approve_company(company_id: int):
    data = request.get_json(silent=True) or {}
    decision = str(data.get("approval_status", "")).strip()
    if decision not in {"approved", "rejected", "pending"}:
        return api_error("VALIDATION_ERROR", "approval_status must be 'approved', 'rejected', or 'pending'.", 400)

    db = get_db()
    comp = db.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if not comp:
        return api_error("NOT_FOUND", "Company not found.", 404)

    db.execute(
        "UPDATE companies SET approval_status = ?, updated_at = ? WHERE id = ?",
        (decision, utc_now_iso(), company_id),
    )
    notify_user(
        comp["recruiter_user_id"],
        f"Company Profile {decision.title()}",
        f"Your company '{comp['company_name']}' status has been updated to '{decision}' by the Placement Officer.",
        category="info",
    )
    log_audit_event(g.current_user["id"], f"company.{decision}", "company", company_id, {"company_name": comp["company_name"]})
    db.commit()
    return jsonify({"message": f"Company marked as '{decision}'."})


@admin_bp.patch("/jobs/<int:job_id>/status")
@roles_required("admin")
def admin_update_job_status(job_id: int):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).strip()
    if new_status not in JOB_STATUSES:
        return api_error("VALIDATION_ERROR", f"Invalid status. Allowed: {', '.join(sorted(JOB_STATUSES))}.", 400)

    db = get_db()
    job = db.execute(
        "SELECT j.*, c.recruiter_user_id, c.company_name FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    if not job:
        return api_error("NOT_FOUND", "Drive not found.", 404)

    db.execute("UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?", (new_status, utc_now_iso(), job_id))
    notify_user(
        job["recruiter_user_id"],
        f"Drive Status: {job['title']}",
        f"Placement drive '{job['title']}' has been updated to '{new_status}'.",
        category="info",
    )
    log_audit_event(g.current_user["id"], "job.status_change", "job", job_id, {"status": new_status})
    db.commit()
    return jsonify({"message": f"Drive status updated to '{new_status}'."})


@admin_bp.get("/audit-events")
@roles_required("admin")
def list_audit_events():
    db = get_db()
    rows = db.execute(
        """
        SELECT ae.*, u.name AS actor_name, u.role AS actor_role
        FROM audit_events ae
        LEFT JOIN users u ON u.id = ae.actor_user_id
        ORDER BY ae.timestamp DESC, ae.id DESC
        LIMIT 80
        """
    ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["details"] = json.loads(r["details_json"] or "{}")
        out.append(item)
    return jsonify({"events": out})


@admin_bp.get("/export/placements.csv")
@roles_required("admin")
def export_placements_csv():
    db = get_db()
    rows = db.execute(
        """
        SELECT s.usn, u.name, s.department, s.batch_year, s.cgpa,
               c.company_name, j.title AS role_title, a.status, a.similarity_score, a.applied_at
        FROM applications a
        JOIN students s ON s.id = a.student_id
        JOIN users u ON u.id = s.user_id
        JOIN jobs j ON j.id = a.job_id
        JOIN companies c ON c.id = j.company_id
        ORDER BY a.applied_at DESC
        """
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["USN", "Student Name", "Department", "Batch", "CGPA", "Company", "Role", "Status", "Similarity Score (not probability)", "Applied At"])
    for r in rows:
        writer.writerow([r["usn"], r["name"], r["department"], r["batch_year"], r["cgpa"], r["company_name"], r["role_title"], r["status"], r["similarity_score"], r["applied_at"]])

    log_audit_event(g.current_user["id"], "report.export_csv", "report", "placements", {"rows": len(rows)}, commit=True)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=campus_placements_report.csv"},
    )
