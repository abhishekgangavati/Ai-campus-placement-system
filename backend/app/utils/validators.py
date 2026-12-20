"""Input validation helpers and controlled enums."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USN_RE = re.compile(r"^[A-Za-z0-9\-/]{4,24}$")

ALLOWED_SELF_REGISTER_ROLES = {"student", "recruiter", "mentor"}
ALL_ROLES = {"student", "recruiter", "mentor", "admin"}
DEPARTMENTS = ["CSE", "ISE", "ECE", "EEE", "ME", "Civil", "AI & ML", "Data Science"]
JOB_STATUSES = {"draft", "pending_approval", "published", "closed", "archived"}
APPLICATION_STATUSES = {"submitted", "under_review", "shortlisted", "selected", "rejected", "withdrawn"}
PROFICIENCIES = {"Beginner", "Intermediate", "Advanced"}


def validate_email(email: str) -> bool:
    return bool(email and EMAIL_RE.match(email.strip()))


def validate_password(password: str) -> str | None:
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def validate_student_profile_payload(data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    usn = str(data.get("usn", "") or "").strip()
    if usn and not USN_RE.match(usn):
        errors["usn"] = "USN must be 4–24 alphanumeric characters (dashes/slashes allowed)."

    if "cgpa" in data and data["cgpa"] not in (None, ""):
        try:
            cgpa = float(data["cgpa"])
            if cgpa < 0.0 or cgpa > 10.0:
                errors["cgpa"] = "CGPA must be between 0.0 and 10.0."
        except (TypeError, ValueError):
            errors["cgpa"] = "CGPA must be a valid number."

    if "percentage" in data and data["percentage"] not in (None, ""):
        try:
            pct = float(data["percentage"])
            if pct < 0.0 or pct > 100.0:
                errors["percentage"] = "Percentage must be between 0 and 100."
        except (TypeError, ValueError):
            errors["percentage"] = "Percentage must be a valid number."

    if "backlog_count" in data and data["backlog_count"] not in (None, ""):
        try:
            bl = int(data["backlog_count"])
            if bl < 0 or bl > 30:
                errors["backlog_count"] = "Active backlogs must be an integer between 0 and 30."
        except (TypeError, ValueError):
            errors["backlog_count"] = "Active backlogs must be a whole number."

    if "batch_year" in data and data["batch_year"] not in (None, ""):
        try:
            by = int(data["batch_year"])
            if by < 2015 or by > 2035:
                errors["batch_year"] = "Batch year must be between 2015 and 2035."
        except (TypeError, ValueError):
            errors["batch_year"] = "Batch year must be a valid year."

    return errors


def parse_iso_date(value: str | None) -> datetime | None:
    if not value:
        return None
    cleaned = value.strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(cleaned)
    except ValueError:
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(cleaned, fmt)
            except ValueError:
                continue
        return None


def safe_str_list(value: Any, max_items: int = 50) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        items = [str(part).strip() for part in value]
    else:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if not item:
            continue
        low = item.lower()
        if low not in seen:
            seen.add(low)
            result.append(item[:80])
        if len(result) >= max_items:
            break
    return result


def parse_pagination(args) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(100, max(1, int(args.get("per_page", 20))))
    except (TypeError, ValueError):
        per_page = 20
    return page, per_page
