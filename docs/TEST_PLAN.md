# Test Plan

Matches PRD Section 20 (Testing and Acceptance Criteria).

## Automated Tests
Run all unit and integration tests with:
```bash
pytest ai/tests backend/tests -v
```

### AI Module (`ai/tests/test_ai.py`)
- Resume text extraction for `.txt` and unsupported format rejection
- Scanned/empty text detection warnings
- Skill extraction normalization (aliases such as `JS`, `sklearn`, `postgres`, `REST API`)
- TF-IDF + structured skill overlap job matching returns consistent scores, matched/missing lists, and Responsible AI note
- Placement-readiness defaults to transparent checklist when no ML model artifact is present
- Skill-gap recommendations rank missing skills by demand across multiple drives

### Backend API & Security (`backend/tests/test_api.py`)
- Self-registration succeeds for students/recruiters/mentors and **blocks** `admin` role self-assignment
- Invalid login credentials return `401`
- Role-based access control blocks students from `/api/admin/analytics`, `/api/jobs` POST, and other students' resumes
- Profile validation rejects out-of-range CGPA (`> 10` or `< 0`) and invalid backlogs
- File upload rejects disallowed extensions and spoofed magic bytes (e.g., plain text renamed `.pdf`)
- Server-side eligibility blocks ineligible branch, low CGPA, excess backlogs, closed drive, and duplicate applications
- End-to-end happy path: student uploads TXT resume → applies to eligible drive → recruiter reviews & shortlists → student sees status history & notification → admin analytics reconciles counts → CSV export succeeds
