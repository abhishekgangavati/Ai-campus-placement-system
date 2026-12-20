# Database Design

The application uses SQLite for local/prototype deployment (`backend/app/database/schema.sql`) with `PRAGMA foreign_keys = ON`. The normalized relational design migrates directly to MySQL/PostgreSQL for larger institutional deployments.

## Core Entities
1. **`users`** — `id`, `name`, `email` (unique), `password_hash`, `role` (`student|recruiter|admin|mentor`), `status`, `created_at`
2. **`sessions`** — opaque hashed session tokens with expiry (`user_id`, `token_hash`, `expires_at`)
3. **`students`** — `user_id` (unique FK), `usn` (unique), `department`, `batch_year`, `cgpa`, `percentage`, `backlog_count`, `phone`, `bio`, `projects_json`, `internships_json`, `certifications_json`
4. **`student_skills`** — normalized skills per student with `category`, `proficiency`, `source` (`manual|resume_extracted`)
5. **`resumes`** — private file metadata (`secure_file_key` UUID, `original_filename`, `file_type`, `processing_status`, `extracted_text`, `extracted_skills_json`, `parse_warnings_json`, `parser_version`)
6. **`companies`** — `company_name`, `recruiter_user_id`, `industry`, `website`, `location`, `description`, `contact_details`, `approval_status`
7. **`jobs`** — `company_id`, `title`, `role_type`, `description`, `location`, `compensation`, `required_skills_json`, `eligibility_rules_json`, `selection_stages_json`, `application_start`, `application_deadline`, `drive_date`, `status`
8. **`applications`** — unique `(student_id, job_id)`, `resume_id`, `status`, `eligibility_snapshot_json`, `similarity_score`, `reviewer_notes`, timestamps
9. **`application_status_history`** — complete timeline of every status transition and actor
10. **`ai_analyses`** — versioned results for `resume_parse`, `job_match`, `readiness`, and `skill_gap`
11. **`notifications`** — privacy-safe in-app alerts with `read_at`
12. **`audit_events`** — security & shortlist audit log (`actor_user_id`, `action`, `target_type`, `target_id`, `details_json`, `timestamp`)
13. **`mentor_notes`** — faculty mentor guidance attached to students

## Data Ownership
- Only `backend/` reads and writes the database.
- The `ai/` package never modifies student, company, or job records directly.
- Private resume files live in `backend/uploads/resumes/` outside static web roots.
