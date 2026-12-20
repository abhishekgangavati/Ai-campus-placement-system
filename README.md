# AI-Based Campus Placement Management System (CampusPilot AI)

A complete, modular web platform built strictly from the **AI-Based Campus Placement Management System PRD v1.2**, featuring separated `frontend/`, `backend/`, `ai/`, and `docs/` folders, four role-specific portals, backend-enforced eligibility verification, NLP resume parsing, Scikit-learn TF-IDF skill matching, transparent readiness checklists, and placement analytics.

## Folder Structure
```text
campus-placement-management/
├── frontend/      # Responsive HTML5, CSS3, Vanilla JS UI (Student, Recruiter, Mentor, Admin)
├── backend/       # Python Flask REST APIs, SQLite DB, auth/RBAC, eligibility & file security
├── ai/            # Independent NLP parser, TF-IDF matcher, conditional readiness & skill-gap service
├── docs/          # API_DOCUMENTATION.md, DATABASE_DESIGN.md, TEST_PLAN.md
├── .env.example   # Environment configuration template
├── start.sh       # One-command Linux/macOS launcher
├── start.bat      # One-command Windows launcher
└── README.md
```

## Quick Start

### Option 1: One command
```bash
# Linux / macOS
chmod +x start.sh && ./start.sh

# Windows
start.bat
```

### Option 2: Manual
```bash
pip install -r backend/requirements.txt
python backend/run.py
```

Open **`http://127.0.0.1:5000`** in your browser.

### Optional: Run the AI module as a standalone microservice
```bash
python ai/service.py    # runs on http://127.0.0.1:5001
```
Then set `AI_SERVICE_URL=http://127.0.0.1:5001` before starting `backend/run.py`.

## Demo Accounts (Seeded Automatically in Development Mode)
| Role | Email | Password | Portal |
|------|-------|----------|--------|
| **Student** | `student@campus.edu` | `Student@123` | `/student` |
| **Recruiter** | `recruiter@verdanttech.in` | `Recruiter@123` | `/recruiter` |
| **Faculty Mentor** | `mentor@campus.edu` | `Mentor@123` | `/mentor` |
| **Placement Officer / Admin** | `admin@campus.edu` | `Admin@123` | `/admin` |

## Key Features Implemented
- **Role-Based Authentication:** PBKDF2 password hashing, server-side opaque session tokens, HTTP-only cookie + Bearer token support, and prevention of self-assigned admin roles.
- **Student Portal (`/student`):** Academic profile, USN/CGPA/backlog tracking, manual & extracted skill management, projects/internships/certifications, private PDF/DOCX/TXT resume upload & NLP analysis, live drive search with eligibility checks, application timeline & withdrawal, transparent readiness checklist, skill-gap roadmap, and notifications.
- **Recruiter Portal (`/recruiter`):** Company profile management, structured drive creation with branch/CGPA/backlog/batch rules, applicant review sorted by AI similarity estimate, matched/missing skill chips, authorized status updates with audit logs.
- **Faculty Mentor Portal (`/mentor`):** Department progress tracking, support queue for students needing help, and guidance notes delivered as in-app notifications.
- **Placement Officer / Admin Portal (`/admin`):** Placement KPIs, department breakdown charts, top demanded skills, drive-wise funnel, company/drive approvals, shortlist review, audit trail, and CSV report export.

## Running Automated Tests
```bash
pytest ai/tests backend/tests -v
```

## Responsible AI & Security Highlights
- Job-skill match scores are explicitly labelled as **Similarity Measures (not hiring probabilities)**.
- Placement-readiness defaults to a **transparent rule-based checklist** rather than fabricated ML labels. `ai/placement_prediction/train_model.py` is ready to train Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting once consented, labelled institutional CSV data is supplied.
- Uploaded resumes are verified via extension + magic bytes, saved with UUID filenames outside public static folders, and served only after server-side authorization.
