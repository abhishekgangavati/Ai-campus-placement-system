"""AI analysis endpoints wrapping the independent AI service safely."""

from __future__ import annotations

import json

from flask import Blueprint, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.models.entities import get_student_bundle
from app.services.ai_client import analyze_resume, career_plan, match_job, readiness_estimate, skill_gap_analysis
from app.services.file_service import resolve_resume_path
from app.utils.errors import api_error
from app.utils.security import roles_required

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


@ai_bp.post("/resume-analysis")
@roles_required("student")
def resume_analysis():
    db = get_db()
    student = get_student_bundle(db, user_id=g.current_user["id"])
    if not student or not student["active_resume"]:
        return api_error("NOT_FOUND", "Please upload a resume first to run resume analysis.", 404)

    resume_id = student["active_resume"]["id"]
    row = db.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,)).fetchone()
    path = resolve_resume_path(row["secure_file_key"]) if row else None
    if path:
        result = analyze_resume(str(path), file_type=row["file_type"])
        now = utc_now_iso()
        db.execute(
            """
            UPDATE resumes
            SET processing_status = ?, extracted_text = ?, extracted_skills_json = ?,
                parse_warnings_json = ?, parser_version = ?, processed_at = ?
            WHERE id = ?
            """,
            (
                result.get("status", "failed"),
                result.get("extracted_text", ""),
                json.dumps(result.get("extracted_skills", [])),
                json.dumps(result.get("warnings", [])),
                result.get("parser_version", ""),
                now,
                resume_id,
            ),
        )
        db.commit()
        return jsonify({"analysis": result})

    # Seeded demo resume record without physical file: return stored analysis safely
    return jsonify(
        {
            "analysis": {
                "status": row["processing_status"],
                "extracted_skills": json.loads(row["extracted_skills_json"] or "[]"),
                "extracted_text": row["extracted_text"] or "",
                "warnings": json.loads(row["parse_warnings_json"] or "[]"),
                "parser_version": row["parser_version"] or "resume-parser-v1.2",
            }
        }
    )


@ai_bp.post("/job-match")
@roles_required("student", "recruiter", "admin")
def ai_job_match():
    data = request.get_json(silent=True) or {}
    db = get_db()
    user = g.current_user

    job_id = data.get("job_id")
    job_row = None
    if job_id:
        job_row = db.execute(
            "SELECT j.*, c.company_name FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
            (job_id,),
        ).fetchone()
        if not job_row:
            return api_error("NOT_FOUND", "Placement drive not found.", 404)

    if user["role"] == "student":
        student = get_student_bundle(db, user_id=user["id"])
        if not student:
            return api_error("NOT_FOUND", "Student profile not found.", 404)
        cand_skills = student["skill_names"]
        resume_text = ""
        if student["active_resume"]:
            rr = db.execute("SELECT extracted_text FROM resumes WHERE id = ?", (student["active_resume"]["id"],)).fetchone()
            resume_text = rr["extracted_text"] if rr else ""
    else:
        student_id = data.get("student_id")
        if student_id:
            student = get_student_bundle(db, student_id=student_id)
            if not student:
                return api_error("NOT_FOUND", "Student not found.", 404)
            cand_skills = student["skill_names"]
            resume_text = ""
            if student["active_resume"]:
                rr = db.execute("SELECT extracted_text FROM resumes WHERE id = ?", (student["active_resume"]["id"],)).fetchone()
                resume_text = rr["extracted_text"] if rr else ""
        else:
            student = None
            cand_skills = data.get("candidate_skills") or []
            resume_text = data.get("resume_text") or ""

    if job_row:
        req_skills = json.loads(job_row["required_skills_json"] or "[]")
        job_desc = job_row["description"]
        job_title = job_row["title"]
    else:
        req_skills = data.get("job_required_skills") or []
        job_desc = data.get("job_description") or ""
        job_title = data.get("job_title") or ""

    result = match_job(cand_skills, resume_text, req_skills, job_desc, job_title)

    if student and job_row:
        db.execute(
            """
            INSERT INTO ai_analyses (student_id, resume_id, job_id, analysis_type, result_json, model_version, created_at)
            VALUES (?, ?, ?, 'job_match', ?, ?, ?)
            """,
            (
                student["id"],
                student["active_resume"]["id"] if student["active_resume"] else None,
                job_row["id"],
                json.dumps(result),
                result["model_version"],
                utc_now_iso(),
            ),
        )
        db.commit()

    return jsonify({"match": result})


@ai_bp.get("/readiness")
@roles_required("student")
def ai_readiness():
    db = get_db()
    student = get_student_bundle(db, user_id=g.current_user["id"])
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    features = {
        "cgpa": student["cgpa"],
        "backlog_count": student["backlog_count"],
        "skill_count": len(student["skill_names"]),
        "project_count": len(student["projects"]),
        "internship_count": len(student["internships"]),
        "certification_count": len(student["certifications"]),
        "has_resume": student["active_resume"] is not None,
    }
    return jsonify({"readiness": readiness_estimate(features)})


@ai_bp.get("/skill-gap")
@roles_required("student")
def ai_skill_gap():
    db = get_db()
    student = get_student_bundle(db, user_id=g.current_user["id"])
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    job_id = request.args.get("job_id")
    if job_id:
        row = db.execute("SELECT required_skills_json FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return api_error("NOT_FOUND", "Placement drive not found.", 404)
        req_skills = json.loads(row["required_skills_json"] or "[]")
        result = skill_gap_analysis(student["skill_names"], required_skills=req_skills)
    else:
        rows = db.execute("SELECT required_skills_json FROM jobs WHERE status = 'published'").fetchall()
        job_skill_sets = [json.loads(r["required_skills_json"] or "[]") for r in rows]
        result = skill_gap_analysis(student["skill_names"], job_skill_sets=job_skill_sets)

    return jsonify({"skill_gap": result})


@ai_bp.get("/career-plan")
@roles_required("student")
def ai_career_plan():
    db = get_db()
    student = get_student_bundle(db, user_id=g.current_user["id"])
    if not student:
        return api_error("NOT_FOUND", "Student profile not found.", 404)

    rows = db.execute("SELECT required_skills_json FROM jobs WHERE status = 'published'").fetchall()
    job_skill_sets = [json.loads(row["required_skills_json"] or "[]") for row in rows]
    features = {
        "cgpa": student["cgpa"],
        "backlog_count": student["backlog_count"],
        "skill_count": len(student["skill_names"]),
        "project_count": len(student["projects"]),
        "internship_count": len(student["internships"]),
        "certification_count": len(student["certifications"]),
        "has_resume": student["active_resume"] is not None,
    }
    readiness = readiness_estimate(features)
    result = career_plan(student["skill_names"], job_skill_sets, int(readiness["readiness_score"]))
    return jsonify({"career_plan": result})
