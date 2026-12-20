"""Placement drives/jobs CRUD, eligibility preview, application submission, and applicant review."""

from __future__ import annotations

import json
import sqlite3

from flask import Blueprint, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.models.entities import get_student_bundle, serialize_job
from app.services.ai_client import match_job, normalize_skill
from app.services.audit_service import log_audit_event
from app.services.eligibility_service import evaluate_eligibility
from app.services.notification_service import notify_user
from app.utils.errors import api_error
from app.utils.security import get_optional_current_user, login_required, roles_required
from app.utils.validators import JOB_STATUSES, parse_pagination, safe_str_list

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api/jobs")


@jobs_bp.get("")
def list_jobs():
    db = get_db()
    user = get_optional_current_user()
    page, per_page = parse_pagination(request.args)
    offset = (page - 1) * per_page

    search = str(request.args.get("search", "")).strip().lower()
    branch_filter = str(request.args.get("branch", "")).strip().upper()
    role_type = str(request.args.get("role_type", "")).strip()
    status_filter = str(request.args.get("status", "")).strip()
    mine_only = request.args.get("mine", "") == "1"

    conditions = []
    params: list = []

    if user and user["role"] == "admin":
        if status_filter in JOB_STATUSES:
            conditions.append("j.status = ?")
            params.append(status_filter)
    elif user and user["role"] == "recruiter" and mine_only:
        conditions.append("c.recruiter_user_id = ?")
        params.append(user["id"])
        if status_filter in JOB_STATUSES:
            conditions.append("j.status = ?")
            params.append(status_filter)
    else:
        conditions.append("j.status = 'published'")

    if search:
        conditions.append("(LOWER(j.title) LIKE ? OR LOWER(c.company_name) LIKE ? OR LOWER(j.required_skills_json) LIKE ? OR LOWER(j.location) LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like, like])
    if role_type:
        conditions.append("j.role_type = ?")
        params.append(role_type)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    total_row = db.execute(
        f"SELECT COUNT(*) AS cnt FROM jobs j JOIN companies c ON c.id = j.company_id {where_sql}",
        params,
    ).fetchone()

    rows = db.execute(
        f"""
        SELECT j.*, c.company_name, c.industry AS company_industry, c.website AS company_website,
               c.approval_status AS company_approval_status,
               (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status != 'withdrawn') AS applicant_count
        FROM jobs j
        JOIN companies c ON c.id = j.company_id
        {where_sql}
        ORDER BY j.created_at DESC, j.id DESC
        LIMIT ? OFFSET ?
        """,
        params + [per_page, offset],
    ).fetchall()

    student_bundle = None
    applied_map: dict[int, str] = {}
    if user and user["role"] == "student":
        student_bundle = get_student_bundle(db, user_id=user["id"])
        if student_bundle:
            app_rows = db.execute(
                "SELECT job_id, status FROM applications WHERE student_id = ?",
                (student_bundle["id"],),
            ).fetchall()
            applied_map = {r["job_id"]: r["status"] for r in app_rows}

    jobs_out = []
    for row in rows:
        item = serialize_job(row)
        if branch_filter:
            allowed = [str(b).upper() for b in item["eligibility_rules"].get("allowed_branches", [])]
            if allowed and "ALL" not in allowed and branch_filter not in allowed:
                continue
        if student_bundle:
            existing_status = applied_map.get(item["id"])
            item["application_status"] = existing_status
            item["eligibility"] = evaluate_eligibility(
                student_bundle, item, has_existing_application=existing_status is not None and existing_status != "withdrawn"
            )
            resume_text = ""
            if student_bundle["active_resume"]:
                rrow = db.execute(
                    "SELECT extracted_text FROM resumes WHERE id = ?",
                    (student_bundle["active_resume"]["id"],),
                ).fetchone()
                resume_text = rrow["extracted_text"] if rrow else ""
            match_res = match_job(
                student_bundle["skill_names"],
                resume_text,
                item["required_skills"],
                item["description"],
                item["title"],
            )
            item["match_preview"] = {
                "similarity_score": match_res["similarity_score"],
                "alignment_band": match_res["alignment_band"],
                "matched_skills": match_res["matched_skills"],
                "missing_skills": match_res["missing_skills"],
            }
        jobs_out.append(item)

    return jsonify(
        {
            "jobs": jobs_out,
            "pagination": {"page": page, "per_page": per_page, "total": total_row["cnt"]},
        }
    )


@jobs_bp.get("/<int:job_id>")
def get_job(job_id: int):
    db = get_db()
    user = get_optional_current_user()
    row = db.execute(
        """
        SELECT j.*, c.company_name, c.industry AS company_industry, c.website AS company_website,
               c.recruiter_user_id, c.approval_status AS company_approval_status,
               (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status != 'withdrawn') AS applicant_count
        FROM jobs j JOIN companies c ON c.id = j.company_id
        WHERE j.id = ?
        """,
        (job_id,),
    ).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Placement drive not found.", 404)

    if row["status"] != "published":
        if not user or (user["role"] != "admin" and user["id"] != row["recruiter_user_id"]):
            return api_error("FORBIDDEN", "This placement drive is not publicly visible.", 403)

    item = serialize_job(row)
    if user and user["role"] == "student":
        student_bundle = get_student_bundle(db, user_id=user["id"])
        existing = db.execute(
            "SELECT id, status FROM applications WHERE student_id = ? AND job_id = ?",
            (student_bundle["id"], job_id),
        ).fetchone()
        item["application_status"] = existing["status"] if existing else None
        item["eligibility"] = evaluate_eligibility(
            student_bundle, item, has_existing_application=existing is not None and existing["status"] != "withdrawn"
        )
    return jsonify({"job": item})


@jobs_bp.post("")
@roles_required("recruiter", "admin")
def create_job():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if len(title) < 3:
        return api_error("VALIDATION_ERROR", "Job title must be at least 3 characters.", 400, {"title": "Enter a job title."})

    db = get_db()
    user = g.current_user
    if user["role"] == "recruiter":
        company = db.execute("SELECT * FROM companies WHERE recruiter_user_id = ?", (user["id"],)).fetchone()
        if not company:
            return api_error("NOT_FOUND", "Complete your company profile before creating drives.", 404)
        company_id = company["id"]
        requested_status = str(data.get("status", "pending_approval")).strip()
        if company["approval_status"] != "approved" and requested_status == "published":
            status = "pending_approval"
        elif requested_status in {"draft", "pending_approval", "published"}:
            status = requested_status
        else:
            status = "draft"
    else:
        company_id = data.get("company_id")
        if not company_id:
            return api_error("VALIDATION_ERROR", "company_id is required when admin creates a drive.", 400)
        company = db.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
        if not company:
            return api_error("NOT_FOUND", "Company not found.", 404)
        status = str(data.get("status", "published"))
        if status not in JOB_STATUSES:
            status = "published"

    req_skills = [normalize_skill(s) for s in safe_str_list(data.get("required_skills", []))]
    rules_in = data.get("eligibility_rules") or {}
    rules = {
        "allowed_branches": safe_str_list(rules_in.get("allowed_branches", ["ALL"]), max_items=15) or ["ALL"],
        "min_cgpa": float(rules_in["min_cgpa"]) if rules_in.get("min_cgpa") not in (None, "") else 0.0,
        "max_backlogs": int(rules_in["max_backlogs"]) if rules_in.get("max_backlogs") not in (None, "") else 5,
        "allowed_batches": [
            int(b) for b in (rules_in.get("allowed_batches") or []) if str(b).strip().isdigit()
        ],
    }
    stages = safe_str_list(
        data.get("selection_stages") or ["Online Assessment", "Technical Interview", "HR Interview"],
        max_items=8,
    )

    now = utc_now_iso()
    cur = db.execute(
        """
        INSERT INTO jobs (
            company_id, title, role_type, description, location, compensation,
            required_skills_json, eligibility_rules_json, selection_stages_json,
            application_start, application_deadline, drive_date, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            company_id,
            title[:120],
            str(data.get("role_type", "Full-Time"))[:40],
            str(data.get("description", ""))[:3000],
            str(data.get("location", "Bengaluru / Hybrid"))[:120],
            str(data.get("compensation", ""))[:80],
            json.dumps(req_skills),
            json.dumps(rules),
            json.dumps(stages),
            data.get("application_start") or None,
            data.get("application_deadline") or None,
            data.get("drive_date") or None,
            status,
            now,
            now,
        ),
    )
    job_id = cur.lastrowid
    log_audit_event(user["id"], "job.create", "job", job_id, {"status": status, "title": title})
    db.commit()

    row = db.execute(
        """
        SELECT j.*, c.company_name, c.industry AS company_industry, c.website AS company_website,
               c.approval_status AS company_approval_status, 0 AS applicant_count
        FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?
        """,
        (job_id,),
    ).fetchone()
    return jsonify({"job": serialize_job(row), "message": f"Drive created with status '{status}'."}), 201


@jobs_bp.put("/<int:job_id>")
@roles_required("recruiter", "admin")
def update_job(job_id: int):
    db = get_db()
    user = g.current_user
    row = db.execute(
        "SELECT j.*, c.recruiter_user_id, c.approval_status FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Placement drive not found.", 404)
    if user["role"] == "recruiter" and row["recruiter_user_id"] != user["id"]:
        return api_error("FORBIDDEN", "You can only edit drives belonging to your company.", 403)

    data = request.get_json(silent=True) or {}
    title = str(data.get("title", row["title"])).strip()
    status = str(data.get("status", row["status"])).strip()
    if status not in JOB_STATUSES:
        status = row["status"]
    if user["role"] == "recruiter" and status == "published" and row["approval_status"] != "approved":
        status = "pending_approval"

    req_skills = (
        [normalize_skill(s) for s in safe_str_list(data["required_skills"])]
        if "required_skills" in data
        else json.loads(row["required_skills_json"] or "[]")
    )
    if "eligibility_rules" in data and isinstance(data["eligibility_rules"], dict):
        ri = data["eligibility_rules"]
        rules = {
            "allowed_branches": safe_str_list(ri.get("allowed_branches", ["ALL"]), max_items=15) or ["ALL"],
            "min_cgpa": float(ri["min_cgpa"]) if ri.get("min_cgpa") not in (None, "") else 0.0,
            "max_backlogs": int(ri["max_backlogs"]) if ri.get("max_backlogs") not in (None, "") else 5,
            "allowed_batches": [int(b) for b in (ri.get("allowed_batches") or []) if str(b).strip().isdigit()],
        }
    else:
        rules = json.loads(row["eligibility_rules_json"] or "{}")

    now = utc_now_iso()
    db.execute(
        """
        UPDATE jobs
        SET title = ?, role_type = ?, description = ?, location = ?, compensation = ?,
            required_skills_json = ?, eligibility_rules_json = ?,
            application_start = ?, application_deadline = ?, drive_date = ?,
            status = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            title[:120],
            str(data.get("role_type", row["role_type"]))[:40],
            str(data.get("description", row["description"]))[:3000],
            str(data.get("location", row["location"]))[:120],
            str(data.get("compensation", row["compensation"]))[:80],
            json.dumps(req_skills),
            json.dumps(rules),
            data.get("application_start", row["application_start"]),
            data.get("application_deadline", row["application_deadline"]),
            data.get("drive_date", row["drive_date"]),
            status,
            now,
            job_id,
        ),
    )
    log_audit_event(user["id"], "job.update", "job", job_id, {"status": status}, commit=True)
    updated = db.execute(
        """
        SELECT j.*, c.company_name, c.industry AS company_industry, c.website AS company_website,
               c.approval_status AS company_approval_status,
               (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status != 'withdrawn') AS applicant_count
        FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?
        """,
        (job_id,),
    ).fetchone()
    return jsonify({"job": serialize_job(updated), "message": "Drive updated."})


@jobs_bp.post("/<int:job_id>/apply")
@roles_required("student")
def apply_to_job(job_id: int):
    db = get_db()
    student = get_student_bundle(db, user_id=g.current_user["id"])
    if not student:
        return api_error("NOT_FOUND", "Complete your student profile before applying.", 404)

    job_row = db.execute(
        """
        SELECT j.*, c.company_name, c.recruiter_user_id
        FROM jobs j JOIN companies c ON c.id = j.company_id
        WHERE j.id = ?
        """,
        (job_id,),
    ).fetchone()
    if not job_row:
        return api_error("NOT_FOUND", "Placement drive not found.", 404)

    job = serialize_job(job_row)
    existing = db.execute(
        "SELECT id, status FROM applications WHERE student_id = ? AND job_id = ?",
        (student["id"], job_id),
    ).fetchone()
    has_active_dup = existing is not None and existing["status"] != "withdrawn"

    # Re-evaluate eligibility strictly server-side (PRD Section 7.6 & 17)
    eligibility = evaluate_eligibility(student, job, has_existing_application=has_active_dup)
    if not eligibility["eligible"]:
        code = "DUPLICATE_APPLICATION" if has_active_dup else "NOT_ELIGIBLE"
        status_http = 409 if has_active_dup else 400
        return api_error(
            code,
            eligibility["reasons"][0],
            status_http,
            {"eligibility": "; ".join(eligibility["reasons"])},
        )

    # Compute AI similarity score for recruiter decision-support (never blocks application)
    resume_id = student["active_resume"]["id"] if student["active_resume"] else None
    resume_text = ""
    if resume_id:
        rrow = db.execute("SELECT extracted_text FROM resumes WHERE id = ?", (resume_id,)).fetchone()
        resume_text = rrow["extracted_text"] if rrow else ""

    try:
        match_result = match_job(
            student["skill_names"],
            resume_text,
            job["required_skills"],
            job["description"],
            job["title"],
        )
        similarity_score = match_result["similarity_score"]
    except Exception:
        match_result = None
        similarity_score = None

    now = utc_now_iso()
    try:
        if existing and existing["status"] == "withdrawn":
            app_id = existing["id"]
            db.execute(
                """
                UPDATE applications
                SET resume_id = ?, status = 'submitted', eligibility_snapshot_json = ?,
                    similarity_score = ?, applied_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (resume_id, json.dumps(eligibility), similarity_score, now, now, app_id),
            )
        else:
            cur = db.execute(
                """
                INSERT INTO applications (
                    student_id, job_id, resume_id, status, eligibility_snapshot_json,
                    similarity_score, applied_at, updated_at
                ) VALUES (?, ?, ?, 'submitted', ?, ?, ?, ?)
                """,
                (student["id"], job_id, resume_id, json.dumps(eligibility), similarity_score, now, now),
            )
            app_id = cur.lastrowid

        db.execute(
            """
            INSERT INTO application_status_history (application_id, old_status, new_status, changed_by_user_id, note, changed_at)
            VALUES (?, NULL, 'submitted', ?, 'Application submitted after server-side eligibility check', ?)
            """,
            (app_id, g.current_user["id"], now),
        )
        if match_result:
            db.execute(
                """
                INSERT INTO ai_analyses (student_id, resume_id, job_id, analysis_type, result_json, model_version, created_at)
                VALUES (?, ?, ?, 'job_match', ?, ?, ?)
                """,
                (
                    student["id"],
                    resume_id,
                    job_id,
                    json.dumps(match_result),
                    match_result["model_version"],
                    now,
                ),
            )
        notify_user(
            g.current_user["id"],
            f"Application Submitted: {job['title']}",
            f"Your application for {job['title']} at {job['company_name']} has been submitted and passed eligibility verification.",
            category="application",
        )
        # Privacy-safe recruiter notification (no private student details in preview)
        notify_user(
            job_row["recruiter_user_id"],
            f"New Application: {job['title']}",
            f"A new eligible candidate applied for your '{job['title']}' placement drive.",
            category="application",
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return api_error("DUPLICATE_APPLICATION", "You have already applied to this placement drive.", 409)

    return jsonify(
        {
            "application": {
                "id": app_id,
                "job_id": job_id,
                "status": "submitted",
                "similarity_score": similarity_score,
                "applied_at": now,
            },
            "eligibility": eligibility,
            "match": match_result,
            "message": f"Successfully applied to {job['title']}!",
        }
    ), 201


@jobs_bp.get("/<int:job_id>/applicants")
@roles_required("recruiter", "admin")
def list_applicants(job_id: int):
    db = get_db()
    user = g.current_user
    job_row = db.execute(
        "SELECT j.*, c.recruiter_user_id, c.company_name FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    if not job_row:
        return api_error("NOT_FOUND", "Placement drive not found.", 404)
    if user["role"] == "recruiter" and job_row["recruiter_user_id"] != user["id"]:
        return api_error("FORBIDDEN", "You can only view applicants for your own company's drives.", 403)

    req_skills = json.loads(job_row["required_skills_json"] or "[]")
    rows = db.execute(
        """
        SELECT a.*, s.usn, s.department, s.batch_year, s.cgpa, s.backlog_count, s.id AS stu_id,
               u.name AS student_name, u.email AS student_email,
               r.original_filename AS resume_filename, r.extracted_text AS resume_text
        FROM applications a
        JOIN students s ON s.id = a.student_id
        JOIN users u ON u.id = s.user_id
        LEFT JOIN resumes r ON r.id = a.resume_id
        WHERE a.job_id = ?
        ORDER BY COALESCE(a.similarity_score, -1) DESC, a.applied_at DESC
        """,
        (job_id,),
    ).fetchall()

    applicants = []
    for row in rows:
        skills_rows = db.execute(
            "SELECT skill_name FROM student_skills WHERE student_id = ?", (row["stu_id"],)
        ).fetchall()
        cand_skills = [sr["skill_name"] for sr in skills_rows]
        match_info = match_job(
            cand_skills,
            row["resume_text"] or "",
            req_skills,
            job_row["description"],
            job_row["title"],
        )
        applicants.append(
            {
                "application_id": row["id"],
                "student_id": row["stu_id"],
                "student_name": row["student_name"],
                "student_email": row["student_email"],
                "usn": row["usn"] or "",
                "department": row["department"] or "",
                "batch_year": row["batch_year"],
                "cgpa": round(float(row["cgpa"] or 0.0), 2),
                "backlog_count": int(row["backlog_count"] or 0),
                "skills": cand_skills,
                "status": row["status"],
                "reviewer_notes": row["reviewer_notes"] or "",
                "resume_id": row["resume_id"],
                "resume_filename": row["resume_filename"],
                "similarity_score": match_info["similarity_score"],
                "alignment_band": match_info["alignment_band"],
                "matched_skills": match_info["matched_skills"],
                "missing_skills": match_info["missing_skills"],
                "score_label": match_info["score_label"],
                "applied_at": row["applied_at"],
                "updated_at": row["updated_at"],
            }
        )

    return jsonify(
        {
            "job": {"id": job_row["id"], "title": job_row["title"], "company_name": job_row["company_name"], "required_skills": req_skills},
            "applicants": applicants,
            "human_review_notice": "Similarity scores are decision-support aids only. All shortlist and selection decisions require authorized human review.",
        }
    )
