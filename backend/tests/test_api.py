"""Integration & security tests covering PRD Section 20 acceptance criteria."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test_campus.db"
    upload_dir = tmp_path / "resumes"
    app = create_app(
        "testing",
        {
            "DATABASE_PATH": str(db_path),
            "UPLOAD_FOLDER": str(upload_dir),
            "AUTO_APPROVE_COMPANIES": True,
            "SEED_DEMO_DATA": False,
        },
    )
    with app.test_client() as c:
        yield c


def _register(client, name, email, password, role, **extra):
    payload = {"name": name, "email": email, "password": password, "role": role, **extra}
    return client.post("/api/auth/register", json=payload)


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_self_registration_blocked(client):
    res = _register(client, "Hacker", "evil@campus.edu", "Secret@123", "admin")
    assert res.status_code == 400
    assert "role" in res.get_json()["error"]["field_errors"]


def test_invalid_login_fails_safely(client):
    res = client.post("/api/auth/login", json={"email": "nobody@campus.edu", "password": "wrong"})
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_student_rbac_and_profile_validation(client):
    reg = _register(client, "Aarav", "aarav@campus.edu", "Student@123", "student", department="CSE", usn="1BG23CS101")
    assert reg.status_code == 201
    token = reg.get_json()["token"]

    # Student cannot access admin analytics
    forbidden = client.get("/api/admin/analytics", headers=_auth_header(token))
    assert forbidden.status_code == 403

    # Out-of-range CGPA rejected
    bad_cgpa = client.put(
        "/api/students/me",
        headers=_auth_header(token),
        json={"cgpa": 11.5, "backlog_count": 0, "department": "CSE", "batch_year": 2027},
    )
    assert bad_cgpa.status_code == 400
    assert "cgpa" in bad_cgpa.get_json()["error"]["field_errors"]


def test_spoofed_pdf_upload_rejected(client):
    reg = _register(client, "Diya", "diya@campus.edu", "Student@123", "student")
    token = reg.get_json()["token"]

    fake_pdf = (io.BytesIO(b"not really a pdf file"), "malicious.pdf")
    res = client.post(
        "/api/resumes",
        headers=_auth_header(token),
        data={"file": fake_pdf},
        content_type="multipart/form-data",
    )
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "INVALID_FILE"


def test_end_to_end_eligibility_apply_match_and_review(client):
    # Register recruiter and publish drive
    rec = _register(client, "Priya", "priya@corp.in", "Recruiter@123", "recruiter", company_name="Verdant Tech")
    assert rec.status_code == 201
    rec_token = rec.get_json()["token"]

    drive_res = client.post(
        "/api/jobs",
        headers=_auth_header(rec_token),
        json={
            "title": "Backend Engineer",
            "description": "Build Python Flask REST APIs with SQLite and Git.",
            "required_skills": ["Python", "Flask", "SQL", "Git"],
            "eligibility_rules": {
                "allowed_branches": ["CSE"],
                "min_cgpa": 7.5,
                "max_backlogs": 0,
                "allowed_batches": [2027],
            },
            "status": "published",
        },
    )
    assert drive_res.status_code == 201
    job_id = drive_res.get_json()["job"]["id"]

    # Register ineligible student (ECE, low CGPA)
    inelig = _register(client, "Rohan", "rohan@campus.edu", "Student@123", "student")
    inelig_token = inelig.get_json()["token"]
    client.put(
        "/api/students/me",
        headers=_auth_header(inelig_token),
        json={"department": "ECE", "cgpa": 6.5, "backlog_count": 1, "batch_year": 2027, "usn": "1BG23EC099"},
    )
    blocked = client.post(f"/api/jobs/{job_id}/apply", headers=_auth_header(inelig_token), json={})
    assert blocked.status_code == 400
    assert blocked.get_json()["error"]["code"] == "NOT_ELIGIBLE"

    # Register eligible student, upload valid TXT resume, apply
    elig = _register(client, "Meera", "meera@campus.edu", "Student@123", "student")
    elig_token = elig.get_json()["token"]
    client.put(
        "/api/students/me",
        headers=_auth_header(elig_token),
        json={"department": "CSE", "cgpa": 8.9, "backlog_count": 0, "batch_year": 2027, "usn": "1BG23CS088"},
    )
    resume_bytes = io.BytesIO(b"Meera. Skills: Python, Flask, SQL, REST APIs, Git. Built backend apps.")
    up = client.post(
        "/api/resumes",
        headers=_auth_header(elig_token),
        data={"file": (resume_bytes, "meera_resume.txt")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    resume_id = up.get_json()["resume"]["id"]
    assert "Python" in up.get_json()["analysis"]["extracted_skills"]

    # Other student cannot download Meera's resume (IDOR protection)
    idor = client.get(f"/api/resumes/{resume_id}/download", headers=_auth_header(inelig_token))
    assert idor.status_code == 403

    # Apply succeeds and duplicate blocked
    apply_ok = client.post(f"/api/jobs/{job_id}/apply", headers=_auth_header(elig_token), json={})
    assert apply_ok.status_code == 201
    app_id = apply_ok.get_json()["application"]["id"]
    assert apply_ok.get_json()["match"]["similarity_score"] > 50

    dup = client.post(f"/api/jobs/{job_id}/apply", headers=_auth_header(elig_token), json={})
    assert dup.status_code == 409

    # Recruiter views applicants and shortlists
    applicants = client.get(f"/api/jobs/{job_id}/applicants", headers=_auth_header(rec_token))
    assert applicants.status_code == 200
    assert len(applicants.get_json()["applicants"]) == 1

    shortlist = client.patch(
        f"/api/applications/{app_id}/status",
        headers=_auth_header(rec_token),
        json={"status": "shortlisted", "note": "Great Flask profile"},
    )
    assert shortlist.status_code == 200

    # Student receives notification
    notifs = client.get("/api/notifications", headers=_auth_header(elig_token))
    assert any("Shortlisted" in n["message"] or "Backend Engineer" in n["title"] for n in notifs.get_json()["notifications"])
