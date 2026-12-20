"""Company profile endpoints for recruiters."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.database.db import get_db, utc_now_iso
from app.services.audit_service import log_audit_event
from app.utils.errors import api_error
from app.utils.security import roles_required

companies_bp = Blueprint("companies", __name__, url_prefix="/api/companies")


@companies_bp.get("/me")
@roles_required("recruiter")
def get_my_company():
    db = get_db()
    row = db.execute("SELECT * FROM companies WHERE recruiter_user_id = ?", (g.current_user["id"],)).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Company profile not found.", 404)
    return jsonify({"company": dict(row)})


@companies_bp.put("/me")
@roles_required("recruiter")
def update_my_company():
    data = request.get_json(silent=True) or {}
    company_name = str(data.get("company_name", "")).strip()
    if len(company_name) < 2:
        return api_error("VALIDATION_ERROR", "Company name is required.", 400, {"company_name": "Enter a valid company name."})

    db = get_db()
    row = db.execute("SELECT id FROM companies WHERE recruiter_user_id = ?", (g.current_user["id"],)).fetchone()
    if not row:
        return api_error("NOT_FOUND", "Company profile not found.", 404)

    now = utc_now_iso()
    db.execute(
        """
        UPDATE companies
        SET company_name = ?, industry = ?, website = ?, location = ?,
            description = ?, contact_details = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            company_name[:120],
            str(data.get("industry", "")).strip()[:80],
            str(data.get("website", "")).strip()[:200],
            str(data.get("location", "")).strip()[:120],
            str(data.get("description", "")).strip()[:1200],
            str(data.get("contact_details", "")).strip()[:300],
            now,
            row["id"],
        ),
    )
    log_audit_event(g.current_user["id"], "company.update", "company", row["id"], commit=True)
    updated = db.execute("SELECT * FROM companies WHERE id = ?", (row["id"],)).fetchone()
    return jsonify({"company": dict(updated), "message": "Company profile saved."})
