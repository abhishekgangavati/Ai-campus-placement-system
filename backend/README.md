# Backend API Service (Python Flask)

Owns authentication, role-based access control, eligibility verification, SQLite persistence, private resume storage, notifications, audit events, and orchestration of the `ai/` module.

## Quick Start
```bash
pip install -r requirements.txt
python run.py
```
Then open `http://127.0.0.1:5000` in your browser.

## Demo Accounts (Seeded in Development Mode)
| Role | Email | Password |
|------|-------|----------|
| Student | `student@campus.edu` | `Student@123` |
| Recruiter | `recruiter@verdanttech.in` | `Recruiter@123` |
| Faculty / Mentor | `mentor@campus.edu` | `Mentor@123` |
| Placement Officer / Admin | `admin@campus.edu` | `Admin@123` |

## Security Notes
- Uploaded resumes are validated by extension **and** magic bytes, renamed to UUID keys, stored outside public static folders (`backend/uploads/resumes/`), and served only after server-side authorization checks.
- Set a strong `SECRET_KEY` and `SEED_DEMO_DATA=0` in production environments.
