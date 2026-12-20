"""Student profile, skills, and private resume upload/download endpoints."""

from __future__ import annotations

import json
import sqlite3

from flask import Blueprint, g, jsonify, request, send_file

from app.database.db import get_db, utc_now_iso
from app.models.entities import get_student_bundle
from app.services.ai_client import analyze_resume, normalize_skill, skill_category
from app.services.audit_service import log_audit_event
from app.services.file_service import resolve_resume_path, save_resume_upload
from app.utils.errors import api_error
from app.utils.security import login_required, roles_required
from app.utils.validators import PROFICIENCIES, validate_student_profile_payload

students_bp = Blueprint("students", __name__, url_prefix="/api")


@students_bp.get("/students/me")
@roles_required("student")
def get_my_profile():
    db = get_db()
    bundle = get_student_bundle(db, user_id=g.current_user["id"])
    if not bundle:
        return api_error("NOT_FOUND", "Student profile not found.", 404)
    return jsonify({"student": bundle})


@students_bp.put("/students/me")
@roles_required("student")
def update_my_profile():
    data = request.get_json(silent=True) or {}
    errors = validate_student_profile_payload(data)
    if errors:
        return api_error("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, errors)

    db = get_db()
    row = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Student profile not found.", 404)
    student_id = row["id"]

    usn = str(data.get("usn", "")).strip().upper() or None
    department = str(data.get("department", "")).strip()
    batch_year = int(data["batch_year"]) if data.get("batch_year") not in (None, "") else None
    cgpa = float(data["cgpa"]) if data.get("cgpa") not in (None, "") else 0.0
    percentage = float(data["percentage"]) if data.get("percentage") not in (None, "") else None
    backlog_count = int(data["backlog_count"]) if data.get("backlog_count") not in (None, "") else 0
    phone = str(data.get("phone", "")).strip()[:24]
    bio = str(data.get("bio", "")).strip()[:600]

    projects = data.get("projects")
    internships = data.get("internships")
    certifications = data.get("certifications")

    now = utc_now_iso()
    try:
        if "name" in data and str(data["name"]).strip():
            db.execute("UPDATE users SET name = ? WHERE id = ?", (str(data["name"]).strip()[:100], g.current_user["id"]))

        current = db.execute("SELECT projects_json, internships_json, certifications_json FROM students WHERE id = ?", (student_id,)).fetchone()
        projects_json = json.dumps(projects) if isinstance(projects, list) else current["projects_json"]
        internships_json = json.dumps(internships) if isinstance(internships, list) else current["internships_json"]
        certifications_json = json.dumps(certifications) if isinstance(certifications, list) else current["certifications_json"]

        db.execute(
            """
            UPDATE students
            SET usn = ?, department = ?, batch_year = ?, cgpa = ?, percentage = ?,
                backlog_count = ?, phone = ?, bio = ?,
                projects_json = ?, internships_json = ?, certifications_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                usn,
                department,
                batch_year,
                cgpa,
                percentage,
                backlog_count,
                phone,
                bio,
                projects_json,
                internships_json,
                certifications_json,
                now,
                student_id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return api_error("DUPLICATE_USN", "That USN is already linked to another student profile.", 409, {"usn": "USN already exists."})

    return jsonify({"student": get_student_bundle(db, student_id=student_id), "message": "Profile updated successfully."})


@students_bp.post("/students/me/skills")
@roles_required("student")
def add_student_skills():
    data = request.get_json(silent=True) or {}
    db = get_db()
    student = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    raw_list = data.get("skills")
    if isinstance(raw_list, str):
        items = [s.strip() for s in raw_list.split(",") if s.strip()]
    elif isinstance(raw_list, list):
        items = [str(s).strip() for s in raw_list if str(s).strip()]
    elif data.get("skill_name"):
        items = [str(data["skill_name"]).strip()]
    else:
        return api_error("VALIDATION_ERROR", "Provide at least one skill name.", 400)

    proficiency = str(data.get("proficiency", "Intermediate")).strip()
    if proficiency not in PROFICIENCIES:
        proficiency = "Intermediate"
    source = "resume_extracted" if data.get("source") == "resume_extracted" else "manual"

    now = utc_now_iso()
    added = []
    for raw in items[:40]:
        canonical = normalize_skill(raw)
        if not canonical:
            continue
        category = skill_category(canonical)
        db.execute(
            """
            INSERT OR IGNORE INTO student_skills (student_id, skill_name, category, proficiency, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (student["id"], canonical, category, proficiency, source, now),
        )
        added.append(canonical)
    db.commit()
    return jsonify({"added": added, "student": get_student_bundle(db, student_id=student["id"])}), 201


@students_bp.delete("/students/me/skills/<int:skill_id>")
@roles_required("student")
def delete_student_skill(skill_id: int):
    db = get_db()
    student = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)
    db.execute("DELETE FROM student_skills WHERE id = ? AND student_id = ?", (skill_id, student["id"]))
    db.commit()
    return jsonify({"message": "Skill removed.", "student": get_student_bundle(db, student_id=student["id"])})


@students_bp.post("/resumes")
@roles_required("student")
def upload_resume():
    if "file" not in request.files:
        return api_error("VALIDATION_ERROR", "No resume file attached. Use form field 'file'.", 400)

    db = get_db()
    student = db.execute("SELECT id FROM students WHERE user_id = ?", (g.current_user["id"],)).fetchone()
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    try:
        stored = save_resume_upload(request.files["file"])
    except ValueError as exc:
        return api_error("INVALID_FILE", str(exc), 400, {"file": str(exc)})

    now = utc_now_iso()
    db.execute("UPDATE resumes SET is_active = 0 WHERE student_id = ?", (student["id"],))
    cur = db.execute(
        """
        INSERT INTO resumes (student_id, original_filename, secure_file_key, file_type, file_size_bytes,
                             upload_time, processing_status, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 'uploaded', 1)
        """,
        (
            student["id"],
            stored["original_filename"],
            stored["secure_file_key"],
            stored["file_type"],
            stored["file_size_bytes"],
            now,
        ),
    )
    resume_id = cur.lastrowid

    # Run AI parsing & skill extraction; failures must not corrupt uploaded record
    ai_result = {}
    try:
        ai_result = analyze_resume(stored["absolute_path"], file_type=stored["file_type"])
        status = ai_result.get("status", "failed")
        extracted_text = ai_result.get("extracted_text", "")
        extracted_skills = ai_result.get("extracted_skills", [])
        warnings = ai_result.get("warnings", [])
        parser_version = ai_result.get("parser_version", "")
        processed_at = ai_result.get("processed_at", now)
    except Exception as exc:
        status = "failed"
        extracted_text = ""
        extracted_skills = []
        warnings = [f"Resume parsing failed safely: {exc}. You can still add skills manually."]
        parser_version = "unavailable"
        processed_at = now

    db.execute(
        """
        UPDATE resumes
        SET processing_status = ?, extracted_text = ?, extracted_skills_json = ?,
            parse_warnings_json = ?, parser_version = ?, processed_at = ?
        WHERE id = ?
        """,
        (
            status,
            extracted_text,
            json.dumps(extracted_skills),
            json.dumps(warnings),
            parser_version,
            processed_at,
            resume_id,
        ),
    )
    db.execute(
        """
        INSERT INTO ai_analyses (student_id, resume_id, job_id, analysis_type, result_json, model_version, created_at)
        VALUES (?, ?, NULL, 'resume_parse', ?, ?, ?)
        """,
        (
            student["id"],
            resume_id,
            json.dumps(
                {
                    "status": status,
                    "extracted_skills": extracted_skills,
                    "warnings": warnings,
                    "word_count": ai_result.get("word_count", 0),
                    "sections": ai_result.get("sections", {}),
                }
            ),
            parser_version,
            now,
        ),
    )
    log_audit_event(g.current_user["id"], "resume.upload", "resume", resume_id, {"status": status, "file_type": stored["file_type"]})
    db.commit()

    bundle = get_student_bundle(db, student_id=student["id"])
    return jsonify(
        {
            "resume": bundle["active_resume"],
            "analysis": {
                "status": status,
                "extracted_skills": extracted_skills,
                "skill_categories": ai_result.get("skill_categories", {}),
                "sections": ai_result.get("sections", {}),
                "warnings": warnings,
                "parser_version": parser_version,
                "note": "Review extracted skills below and choose which ones to add to your profile.",
            },
            "student": bundle,
        }
    ), 201


@students_bp.get("/resumes/<int:resume_id>/download")
@login_required
def download_resume(resume_id: int):
    db = get_db()
    row = db.execute(
        """
        SELECT r.*, s.user_id AS owner_user_id
        FROM resumes r JOIN students s ON s.id = r.student_id
        WHERE r.id = ?
        """,
        (resume_id,),
    ).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Resume not found.", 404)

    user = g.current_user
    allowed = False
    if user["role"] == "admin":
        allowed = True
    elif user["role"] == "student" and row["owner_user_id"] == user["id"]:
        allowed = True
    elif user["role"] == "recruiter":
        # Recruiter can only download resumes of students who applied to their company's drives
        app_check = db.execute(
            """
            SELECT a.id FROM applications a
            JOIN jobs j ON j.id = a.job_id
            JOIN companies c ON c.id = j.company_id
            WHERE a.student_id = ? AND c.recruiter_user_id = ?
            LIMIT 1
            """,
            (row["student_id"], user["id"]),
        ).fetchone()
        allowed = app_check is not None

    if not allowed:
        return api_error("FORBIDDEN", "You are not authorized to download this resume.", 403)

    path = resolve_resume_path(row["secure_file_key"])
    if not path:
        return api_error("NOT_FOUND", "Stored resume file could not be found.", 404)

    log_audit_event(user["id"], "resume.download", "resume", resume_id, {"role": user["role"]}, commit=True)
    return send_file(str(path), as_attachment=True, download_name=row["original_filename"])
