"""Configurable backend eligibility verification engine (PRD Section 17)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.utils.validators import parse_iso_date


def _parse_rules(rules_raw: str | dict | None) -> dict[str, Any]:
    if isinstance(rules_raw, dict):
        return rules_raw
    if isinstance(rules_raw, str):
        try:
            parsed = json.loads(rules_raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def evaluate_eligibility(
    student: dict[str, Any] | None,
    job: dict[str, Any] | None,
    has_existing_application: bool = False,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate all configured placement-drive rules and return exact failure reasons."""
    reasons: list[str] = []
    checks: list[dict[str, Any]] = []
    now = now_dt or datetime.now(timezone.utc)

    if not job:
        return {
            "eligible": False,
            "reasons": ["Placement drive not found."],
            "checks": [],
        }

    # 1. Drive status check
    drive_open = job.get("status") == "published"
    checks.append({"rule": "Drive is published and open", "passed": drive_open})
    if not drive_open:
        reasons.append(f"This placement drive is currently '{job.get('status', 'unavailable')}' and not accepting applications.")

    # 2. Application window check
    start_dt = parse_iso_date(job.get("application_start"))
    deadline_dt = parse_iso_date(job.get("application_deadline"))
    window_ok = True
    if start_dt:
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)
        if now < start_dt:
            window_ok = False
            reasons.append(f"Applications open on {start_dt.strftime('%Y-%m-%d')}.")
    if deadline_dt:
        if deadline_dt.tzinfo is None:
            # Treat date-only deadline as end-of-day UTC
            deadline_dt = deadline_dt.replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        if now > deadline_dt:
            window_ok = False
            reasons.append(f"Application deadline passed on {deadline_dt.strftime('%Y-%m-%d')}.")
    checks.append({"rule": "Within application window", "passed": window_ok})

    # 3. Student profile completeness check
    if not student:
        return {
            "eligible": False,
            "reasons": ["Student profile is missing. Please complete your profile first."],
            "checks": checks,
        }

    missing_fields = []
    if not (student.get("department") or "").strip():
        missing_fields.append("department")
    if student.get("batch_year") in (None, ""):
        missing_fields.append("batch year")
    if student.get("cgpa") in (None, ""):
        missing_fields.append("CGPA")
    profile_ok = len(missing_fields) == 0
    checks.append({"rule": "Required academic profile complete", "passed": profile_ok})
    if not profile_ok:
        reasons.append(f"Complete required profile fields before applying: {', '.join(missing_fields)}.")

    rules = _parse_rules(job.get("eligibility_rules") or job.get("eligibility_rules_json"))

    # 4. Department / Branch check
    allowed_branches = [str(b).strip().upper() for b in (rules.get("allowed_branches") or []) if str(b).strip()]
    student_dept = str(student.get("department") or "").strip().upper()
    if allowed_branches and "ALL" not in allowed_branches:
        branch_ok = student_dept in allowed_branches
        checks.append({
            "rule": f"Branch in {', '.join(rules.get('allowed_branches', []))}",
            "passed": branch_ok,
        })
        if not branch_ok:
            reasons.append(
                f"Branch '{student.get('department') or 'Unset'}' is not in eligible branches ({', '.join(rules.get('allowed_branches', []))})."
            )

    # 5. Minimum CGPA check
    min_cgpa = rules.get("min_cgpa")
    if min_cgpa not in (None, ""):
        min_cgpa_f = float(min_cgpa)
        student_cgpa = float(student.get("cgpa") or 0.0)
        cgpa_ok = student_cgpa >= min_cgpa_f
        checks.append({"rule": f"CGPA >= {min_cgpa_f:.2f}", "passed": cgpa_ok})
        if not cgpa_ok:
            reasons.append(f"CGPA {student_cgpa:.2f} is below the required minimum of {min_cgpa_f:.2f}.")

    # 6. Active Backlog limit check
    max_backlogs = rules.get("max_backlogs")
    if max_backlogs not in (None, ""):
        max_bl_i = int(max_backlogs)
        student_bl = int(student.get("backlog_count") or 0)
        bl_ok = student_bl <= max_bl_i
        checks.append({"rule": f"Active backlogs <= {max_bl_i}", "passed": bl_ok})
        if not bl_ok:
            reasons.append(f"Active backlog count ({student_bl}) exceeds the allowed maximum ({max_bl_i}).")

    # 7. Graduation Batch check
    allowed_batches = [int(b) for b in (rules.get("allowed_batches") or []) if str(b).strip().isdigit()]
    if allowed_batches:
        s_batch = student.get("batch_year")
        batch_ok = s_batch is not None and int(s_batch) in allowed_batches
        checks.append({
            "rule": f"Graduation batch in {', '.join(str(b) for b in allowed_batches)}",
            "passed": batch_ok,
        })
        if not batch_ok:
            reasons.append(
                f"Batch year '{s_batch or 'Unset'}' is not in eligible batches ({', '.join(str(b) for b in allowed_batches)})."
            )

    # 8. Duplicate application check
    dup_ok = not has_existing_application
    checks.append({"rule": "No active duplicate application", "passed": dup_ok})
    if has_existing_application:
        reasons.append("You have already applied to this placement drive.")

    return {
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "checks": checks,
        "rules_evaluated": rules,
    }
