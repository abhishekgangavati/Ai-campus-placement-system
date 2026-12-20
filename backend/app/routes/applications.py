"""Application tracking, withdrawal, and authorized status update endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.services.audit_service import log_audit_event
from app.services.notification_service import notify_user
from app.utils.errors import api_error
from app.utils.security import roles_required
from app.utils.validators import APPLICATION_STATUSES

applications_bp = Blueprint("applications", __name__, url_prefix="/api/applications")


@applications_bp.get("/me")
@roles_required("student")
def my_applications():
    db = get_db()
    student = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not student:
        return jsonify({"applications": []})

    rows = db.execute(
        """
        SELECT a.*, j.title AS job_title, j.role_type, j.location, j.compensation, j.drive_date,
               c.company_name
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN companies c ON c.id = j.company_id
        WHERE a.student_id = ?
        ORDER BY a.updated_at DESC, a.id DESC
        """,
        (student["id"],),
    ).fetchall()

    out = []
    for row in rows:
        hist = db.execute(
            "SELECT old_status, new_status, note, changed_at FROM application_status_history WHERE application_id = ? ORDER BY changed_at ASC, id ASC",
            (row["id"],),
        ).fetchall()
        item = dict(row)
        item["history"] = [dict(h) for h in hist]
        out.append(item)

    return jsonify({"applications": out})


@applications_bp.post("/<int:app_id>/withdraw")
@roles_required("student")
def withdraw_application(app_id: int):
    db = get_db()
    student = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    row = db.execute(
        "SELECT * FROM applications WHERE id = ? AND student_id = ?",
        (app_id, student["id"]),
    ).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Application not found.", 404)
    if row["status"] in {"selected", "withdrawn"}:
        return api_error("INVALID_STATE", f"Cannot withdraw an application with status '{row['status']}'.", 400)

    now = utc_now_iso()
    db.execute("UPDATE applications SET status = 'withdrawn', updated_at = ? WHERE id = ?", (now, app_id))
    db.execute(
        """
        INSERT INTO application_status_history (application_id, old_status, new_status, changed_by_user_id, note, changed_at)
        VALUES (?, ?, 'withdrawn', ?, 'Withdrawn by student', ?)
        """,
        (app_id, row["status"], g.current_user["id"], now),
    )
    db.commit()
    return jsonify({"message": "Application withdrawn.", "status": "withdrawn"})


@applications_bp.patch("/<int:app_id>/status")
@roles_required("recruiter", "admin")
def update_application_status(app_id: int):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).strip()
    note = str(data.get("note", "")).strip()[:400]

    if new_status not in APPLICATION_STATUSES or new_status == "withdrawn":
        return api_error(
            "VALIDATION_ERROR",
            "Status must be one of: submitted, under_review, shortlisted, selected, rejected.",
            400,
        )

    db = get_db()
    user = g.current_user
    row = db.execute(
        """
        SELECT a.*, j.title AS job_title, c.company_name, c.recruiter_user_id, s.user_id AS student_user_id
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN companies c ON c.id = j.company_id
        JOIN students s ON s.id = a.student_id
        WHERE a.id = ?
        """,
        (app_id,),
    ).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Application not found.", 404)
    if user["role"] == "recruiter" and row["recruiter_user_id"] != user["id"]:
        return api_error("FORBIDDEN", "You can only review applications for your own company's drives.", 403)

    now = utc_now_iso()
    db.execute(
        "UPDATE applications SET status = ?, reviewer_notes = ?, updated_at = ? WHERE id = ?",
        (new_status, note or row["reviewer_notes"], now, app_id),
    )
    db.execute(
        """
        INSERT INTO application_status_history (application_id, old_status, new_status, changed_by_user_id, note, changed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (app_id, row["status"], new_status, user["id"], note or f"Updated to {new_status}", now),
    )
    notify_user(
        row["student_user_id"],
        f"Status Update: {row['job_title']}",
        f"Your application for {row['job_title']} at {row['company_name']} is now '{new_status.replace('_', ' ').title()}'.",
        category="status",
    )
    log_audit_event(
        user["id"],
        "application.status_change",
        "application",
        app_id,
        {"old_status": row["status"], "new_status": new_status, "job_title": row["job_title"]},
    )
    db.commit()
    return jsonify({"message": "Application status updated.", "status": new_status})
