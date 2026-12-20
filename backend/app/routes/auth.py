"""Authentication & session endpoints: register, login, logout, me, password recovery info."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, make_response, request

from app.database.db import get_db, utc_now_iso
from app.services.audit_service import log_audit_event
from app.services.auth_service import create_session, hash_password, revoke_session, verify_password
from app.services.notification_service import notify_user
from app.utils.errors import api_error
from app.utils.security import login_required
from app.utils.validators import ALLOWED_SELF_REGISTER_ROLES, validate_email, validate_password

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    requested_role = str(data.get("role", "student")).strip().lower()

    field_errors: dict[str, str] = {}
    if len(name) < 2:
        field_errors["name"] = "Full name must be at least 2 characters."
    if not validate_email(email):
        field_errors["email"] = "Enter a valid email address."
    pw_err = validate_password(password)
    if pw_err:
        field_errors["password"] = pw_err

    # Users cannot self-assign admin role (PRD Section 7.1 & 20)
    if requested_role not in ALLOWED_SELF_REGISTER_ROLES:
        field_errors["role"] = "Self-registration is allowed only for student, recruiter, or mentor roles."

    if field_errors:
        return api_error("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, field_errors)

    db = get_db()
    existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        return api_error("EMAIL_EXISTS", "An account with this email already exists.", 409, {"email": "Email is already registered."})

    now = utc_now_iso()
    pw_hash = hash_password(password)
    cur = db.execute(
        "INSERT INTO users (name, email, password_hash, role, status, created_at) VALUES (?, ?, ?, ?, 'active', ?)",
        (name, email, pw_hash, requested_role, now),
    )
    user_id = cur.lastrowid

    if requested_role == "student":
        usn = str(data.get("usn", "")).strip().upper() or None
        department = str(data.get("department", "")).strip()
        batch_year = data.get("batch_year")
        try:
            batch_val = int(batch_year) if batch_year not in (None, "") else 2027
        except (TypeError, ValueError):
            batch_val = 2027
        db.execute(
            """
            INSERT INTO students (user_id, usn, department, batch_year, cgpa, backlog_count, updated_at)
            VALUES (?, ?, ?, ?, 0.0, 0, ?)
            """,
            (user_id, usn, department, batch_val, now),
        )
        notify_user(
            user_id,
            "Welcome to Campus Placement Portal",
            "Complete your academic profile and upload your resume to unlock eligibility checks and AI skill matching.",
            category="welcome",
        )
    elif requested_role == "recruiter":
        company_name = str(data.get("company_name", "")).strip() or f"{name}'s Organization"
        industry = str(data.get("industry", "")).strip() or "Technology"
        approval = "approved" if current_app.config.get("AUTO_APPROVE_COMPANIES") else "pending"
        db.execute(
            """
            INSERT INTO companies (company_name, recruiter_user_id, industry, approval_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (company_name, user_id, industry, approval, now, now),
        )
        notify_user(
            user_id,
            "Recruiter Account Registered",
            "Your company profile is created and awaiting placement officer approval before drives can be published."
            if approval == "pending"
            else "Your company profile is approved. You can now create placement drives.",
            category="info",
        )
    elif requested_role == "mentor":
        notify_user(
            user_id,
            "Faculty Mentor Access Enabled",
            "You can review authorized student progress and share skill-building guidance.",
            category="welcome",
        )

    log_audit_event(user_id, "user.register", "user", user_id, {"role": requested_role})
    db.commit()

    token, expires_at = create_session(user_id)
    user_payload = {"id": user_id, "name": name, "email": email, "role": requested_role, "status": "active"}
    resp = make_response(jsonify({"user": user_payload, "token": token, "expires_at": expires_at}), 201)
    resp.set_cookie(
        "cpm_session",
        token,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
    )
    return resp


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or not password:
        return api_error("VALIDATION_ERROR", "Email and password are required.", 400)

    db = get_db()
    row = db.execute(
        "SELECT id, name, email, password_hash, role, status, created_at FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return api_error("INVALID_CREDENTIALS", "Invalid email or password.", 401)
    if row["status"] != "active":
        return api_error("ACCOUNT_INACTIVE", "This account is currently suspended or pending activation.", 403)

    token, expires_at = create_session(row["id"])
    log_audit_event(row["id"], "user.login", "user", row["id"], {"role": row["role"]}, commit=True)

    user_payload = {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
        "status": row["status"],
    }
    resp = make_response(jsonify({"user": user_payload, "token": token, "expires_at": expires_at}), 200)
    resp.set_cookie(
        "cpm_session",
        token,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
    )
    return resp


@auth_bp.post("/logout")
@login_required
def logout():
    revoke_session(getattr(g, "current_token", ""))
    resp = make_response(jsonify({"message": "Signed out successfully."}), 200)
    resp.delete_cookie("cpm_session")
    return resp


@auth_bp.get("/me")
@login_required
def me():
    return jsonify({"user": g.current_user})


@auth_bp.post("/forgot-password")
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    if not validate_email(email):
        return api_error("VALIDATION_ERROR", "Please enter a valid institutional email address.", 400)
    # Intentionally generic response to avoid account enumeration
    return jsonify(
        {
            "message": (
                "If an account exists for that email, a recovery request has been noted. "
                "For this local deployment, contact your placement administrator to reset credentials."
            )
        }
    )
