# API Documentation

All endpoints live under `/api` (backend) and `/ai` (optional standalone AI microservice). Errors follow the consistent schema:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable explanation",
    "field_errors": {},
    "request_id": "abc123def456"
  }
}
```

## Authentication
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/auth/register` | Public | Register `student`, `recruiter`, or `mentor` (admin self-registration blocked) |
| `POST` | `/api/auth/login` | Public | Authenticate user, issue server-side session token & cookie |
| `POST` | `/api/auth/logout` | Any | Revoke current session token |
| `GET` | `/api/auth/me` | Any | Return authenticated user profile |
| `POST` | `/api/auth/forgot-password` | Public | Enumeration-safe password recovery request |

## Student & Resume Endpoints
| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| `GET` | `/api/students/me` | student | Get student profile, skills, active resume & completion % |
| `PUT` | `/api/students/me` | student | Update personal/academic profile, projects, internships, certifications |
| `POST` | `/api/students/me/skills` | student | Add manual or confirmed extracted skills |
| `DELETE` | `/api/students/me/skills/{id}` | student | Remove a skill |
| `POST` | `/api/resumes` | student | Upload PDF/DOCX/TXT (`multipart/form-data`, field `file`), parse & extract skills |
| `GET` | `/api/resumes/{id}/download` | owner / authorized recruiter / admin | Authorized private resume download |

## Company, Drives & Applications
| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| `GET` / `PUT` | `/api/companies/me` | recruiter | View or update own company profile |
| `GET` | `/api/jobs` | public / auth | List drives (students get live eligibility & similarity preview) |
| `GET` | `/api/jobs/{id}` | public / auth | Drive detail with rule check breakdown |
| `POST` | `/api/jobs` | recruiter / admin | Create drive with structured skills & eligibility rules |
| `PUT` | `/api/jobs/{id}` | owner / admin | Update owned/authorized drive |
| `POST` | `/api/jobs/{id}/apply` | student | Submit application after strict server-side eligibility verification |
| `GET` | `/api/jobs/{id}/applicants` | owner / admin | List applicants with hybrid similarity & matched/missing skills |
| `GET` | `/api/applications/me` | student | View own applications and full status history |
| `POST` | `/api/applications/{id}/withdraw` | student | Withdraw an active application |
| `PATCH` | `/api/applications/{id}/status` | owner / admin | Update application state with notification & audit log |

## AI Decision-Support
| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| `POST` | `/api/ai/resume-analysis` | student | Re-run parsing & skill extraction on active resume |
| `POST` | `/api/ai/job-match` | student / recruiter / admin | Hybrid TF-IDF + structured skill overlap match |
| `GET` | `/api/ai/readiness` | student | Conditional readiness (transparent checklist by default) |
| `GET` | `/api/ai/skill-gap` | student | Prioritized missing skills across active or target drives |

## Notifications, Mentor & Admin
| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| `GET` | `/api/notifications` | any | Fetch user's notifications & unread count |
| `PATCH` | `/api/notifications/{id}/read` | any | Mark notification read |
| `POST` | `/api/notifications/read-all` | any | Mark all notifications read |
| `GET` | `/api/mentor/overview` | mentor / admin | Cohort readiness overview & support queue |
| `POST` | `/api/mentor/students/{id}/notes` | mentor / admin | Send guidance note to student |
| `GET` | `/api/admin/analytics` | admin | KPIs, department breakdown, drive funnel & demanded skills |
| `GET` | `/api/admin/students` | admin | Registered student directory |
| `GET` | `/api/admin/companies` | admin | Company registrations & approval queue |
| `PATCH` | `/api/admin/companies/{id}/approval` | admin | Approve/reject company |
| `PATCH` | `/api/admin/jobs/{id}/status` | admin | Publish/close/archive drive |
| `GET` | `/api/admin/audit-events` | admin | Immutable audit log |
| `GET` | `/api/admin/export/placements.csv` | admin | Download placements CSV report |

## Standalone AI Microservice (`ai/service.py`)
- `GET /ai/health`
- `POST /ai/resume/parse`
- `POST /ai/resume/skills`
- `POST /ai/match/job`
- `POST /ai/predict/readiness`
- `POST /ai/recommend/skill-gap`
