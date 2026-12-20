"""Data-access helpers for serializing database records cleanly."""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def _loads(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def get_student_bundle(db: sqlite3.Connection, user_id: int | None = None, student_id: int | None = None) -> dict[str, Any] | None:
    if user_id is not None:
        row = db.execute(
            """
            SELECT s.*, u.name, u.email, u.status AS account_status, u.created_at
            FROM students s JOIN users u ON u.id = s.user_id
            WHERE s.user_id = ?
            """,
            (user_id,),
        ).fetchone()
    elif student_id is not None:
        row = db.execute(
            """
            SELECT s.*, u.name, u.email, u.status AS account_status, u.created_at
            FROM students s JOIN users u ON u.id = s.user_id
            WHERE s.id = ?
            """,
            (student_id,),
        ).fetchone()
    else:
        return None

    if not row:
        return None

    skills_rows = db.execute(
        "SELECT id, skill_name, category, proficiency, source, created_at FROM student_skills WHERE student_id = ? ORDER BY category, skill_name",
        (row["id"],),
    ).fetchall()
    active_resume = db.execute(
        """
        SELECT id, original_filename, file_type, file_size_bytes, upload_time,
               processing_status, extracted_text, extracted_skills_json, parse_warnings_json,
               parser_version, processed_at
        FROM resumes
        WHERE student_id = ? AND is_active = 1
        ORDER BY upload_time DESC, id DESC LIMIT 1
        """,
        (row["id"],),
    ).fetchone()

    projects = _loads(row["projects_json"], [])
    internships = _loads(row["internships_json"], [])
    certifications = _loads(row["certifications_json"], [])
    skills = [dict(r) for r in skills_rows]

    resume_dict = None
    if active_resume:
        resume_dict = {
            "id": active_resume["id"],
            "original_filename": active_resume["original_filename"],
            "file_type": active_resume["file_type"],
            "file_size_bytes": active_resume["file_size_bytes"],
            "upload_time": active_resume["upload_time"],
            "processing_status": active_resume["processing_status"],
            "extracted_skills": _loads(active_resume["extracted_skills_json"], []),
            "parse_warnings": _loads(active_resume["parse_warnings_json"], []),
            "parser_version": active_resume["parser_version"],
            "processed_at": active_resume["processed_at"],
            "text_preview": (active_resume["extracted_text"] or "")[:600],
            "text_length": len(active_resume["extracted_text"] or ""),
        }

    # Profile completion percentage (transparent 7-item calculation)
    completed_items = sum(
        1
        for flag in [
            bool((row["usn"] or "").strip()),
            bool((row["department"] or "").strip()),
            row["batch_year"] is not None,
            row["cgpa"] is not None and float(row["cgpa"]) > 0,
            len(skills) >= 3,
            len(projects) >= 1,
            resume_dict is not None,
        ]
        if flag
    )
    completion_pct = round((completed_items / 7) * 100)

    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "name": row["name"],
        "email": row["email"],
        "account_status": row["account_status"],
        "usn": row["usn"] or "",
        "department": row["department"] or "",
        "batch_year": row["batch_year"],
        "cgpa": round(float(row["cgpa"] or 0.0), 2),
        "percentage": row["percentage"],
        "backlog_count": int(row["backlog_count"] or 0),
        "phone": row["phone"] or "",
        "bio": row["bio"] or "",
        "projects": projects,
        "internships": internships,
        "certifications": certifications,
        "skills": skills,
        "skill_names": [s["skill_name"] for s in skills],
        "active_resume": resume_dict,
        "profile_completion": completion_pct,
        "updated_at": row["updated_at"],
    }


def serialize_job(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "company_id": d["company_id"],
        "company_name": d.get("company_name", ""),
        "company_industry": d.get("company_industry", ""),
        "company_website": d.get("company_website", ""),
        "company_approval_status": d.get("company_approval_status", "approved"),
        "title": d["title"],
        "role_type": d["role_type"],
        "description": d["description"],
        "location": d["location"],
        "compensation": d["compensation"] or "",
        "required_skills": _loads(d.get("required_skills_json"), []),
        "eligibility_rules": _loads(d.get("eligibility_rules_json"), {}),
        "selection_stages": _loads(d.get("selection_stages_json"), []),
        "application_start": d["application_start"],
        "application_deadline": d["application_deadline"],
        "drive_date": d["drive_date"],
        "status": d["status"],
        "applicant_count": d.get("applicant_count", 0),
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }
