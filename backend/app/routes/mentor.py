"""Faculty / Mentor progress monitoring and guidance endpoints (PRD FR-19)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.services.ai_client import readiness_estimate
from app.services.notification_service import notify_user
from app.utils.errors import api_error
from app.utils.security import roles_required

mentor_bp = Blueprint("mentor", __name__, url_prefix="/api/mentor")


@mentor_bp.get("/overview")
@roles_required("mentor", "admin")
def mentor_overview():
    db = get_db()
    dept = str(request.args.get("department", "")).strip()
    where = "WHERE s.department = ?" if dept else ""
    params = (dept,) if dept else ()

    rows = db.execute(
        f"""
        SELECT s.id, s.user_id, s.usn, s.department, s.batch_year, s.cgpa, s.backlog_count,
               s.projects_json, s.internships_json, s.certifications_json,
               u.name, u.email,
               (SELECT COUNT(*) FROM student_skills sk WHERE sk.student_id = s.id) AS skill_count,
               (SELECT COUNT(*) FROM resumes r WHERE r.student_id = s.id AND r.is_active = 1) AS has_resume,
               (SELECT COUNT(*) FROM applications a WHERE a.student_id = s.id AND a.status != 'withdrawn') AS application_count,
               (SELECT COUNT(*) FROM applications a WHERE a.student_id = s.id AND a.status = 'shortlisted') AS shortlisted_count,
               (SELECT COUNT(*) FROM applications a WHERE a.student_id = s.id AND a.status = 'selected') AS offers_count
        FROM students s JOIN users u ON u.id = s.user_id
        {where}
        ORDER BY s.department, u.name
        """,
        params,
    ).fetchall()

    import json

    students = []
    ready_count = 0
    needs_support = 0
    for r in rows:
        projects = json.loads(r["projects_json"] or "[]")
        internships = json.loads(r["internships_json"] or "[]")
        certs = json.loads(r["certifications_json"] or "[]")
        readiness = readiness_estimate(
            {
                "cgpa": r["cgpa"],
                "backlog_count": r["backlog_count"],
                "skill_count": r["skill_count"],
                "project_count": len(projects),
                "internship_count": len(internships),
                "certification_count": len(certs),
                "has_resume": bool(r["has_resume"]),
            }
        )
        if readiness["readiness_score"] >= 70:
            ready_count += 1
        elif readiness["readiness_score"] < 55:
            needs_support += 1

        notes_rows = db.execute(
            """
            SELECT m.id, m.note, m.focus_area, m.created_at, u.name AS mentor_name
            FROM mentor_notes m JOIN users u ON u.id = m.mentor_user_id
            WHERE m.student_id = ?
            ORDER BY m.created_at DESC LIMIT 3
            """,
            (r["id"],),
        ).fetchall()

        students.append(
            {
                "student_id": r["id"],
                "user_id": r["user_id"],
                "name": r["name"],
                "usn": r["usn"] or "",
                "department": r["department"] or "Unset",
                "batch_year": r["batch_year"],
                "cgpa": round(float(r["cgpa"] or 0.0), 2),
                "backlog_count": int(r["backlog_count"] or 0),
                "skill_count": r["skill_count"],
                "has_resume": bool(r["has_resume"]),
                "application_count": r["application_count"],
                "shortlisted_count": r["shortlisted_count"],
                "offers_count": r["offers_count"],
                "readiness_score": readiness["readiness_score"],
                "readiness_category": readiness["readiness_category"],
                "recent_notes": [dict(n) for n in notes_rows],
            }
        )

    return jsonify(
        {
            "summary": {
                "total_students": len(students),
                "ready_students": ready_count,
                "needs_support": needs_support,
            },
            "students": students,
        }
    )


@mentor_bp.post("/students/<int:student_id>/notes")
@roles_required("mentor", "admin")
def add_mentor_note(student_id: int):
    data = request.get_json(silent=True) or {}
    note = str(data.get("note", "")).strip()
    focus_area = str(data.get("focus_area", "General Preparation")).strip()[:80]
    if len(note) < 5:
        return api_error("VALIDATION_ERROR", "Guidance note must be at least 5 characters.", 400)

    db = get_db()
    student = db.execute("SELECT id, user_id FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        return api_error("NOT_FOUND", "Student not found.", 404)

    db.execute(
        "INSERT INTO mentor_notes (mentor_user_id, student_id, note, focus_area, created_at) VALUES (?, ?, ?, ?, ?)",
        (g.current_user["id"], student_id, note[:600], focus_area, utc_now_iso()),
    )
    notify_user(
        student["user_id"],
        f"New Mentor Guidance: {focus_area}",
        note[:220],
        category="mentor",
    )
    db.commit()
    return jsonify({"message": "Guidance note sent to student."}), 201
