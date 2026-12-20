-- Normalized SQLite Schema for AI-Based Campus Placement Management System
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'recruiter', 'admin', 'mentor')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'pending')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    usn TEXT UNIQUE,
    department TEXT NOT NULL DEFAULT '',
    batch_year INTEGER,
    cgpa REAL DEFAULT 0.0,
    percentage REAL,
    backlog_count INTEGER NOT NULL DEFAULT 0,
    phone TEXT DEFAULT '',
    bio TEXT DEFAULT '',
    projects_json TEXT NOT NULL DEFAULT '[]',
    internships_json TEXT NOT NULL DEFAULT '[]',
    certifications_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS student_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    skill_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other',
    proficiency TEXT NOT NULL DEFAULT 'Intermediate' CHECK (proficiency IN ('Beginner', 'Intermediate', 'Advanced')),
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'resume_extracted')),
    created_at TEXT NOT NULL,
    UNIQUE (student_id, skill_name COLLATE NOCASE),
    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    original_filename TEXT NOT NULL,
    secure_file_key TEXT NOT NULL UNIQUE,
    file_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    upload_time TEXT NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'uploaded'
        CHECK (processing_status IN ('uploaded', 'parsed', 'ocr_required', 'empty', 'unsupported', 'failed')),
    extracted_text TEXT NOT NULL DEFAULT '',
    extracted_skills_json TEXT NOT NULL DEFAULT '[]',
    parse_warnings_json TEXT NOT NULL DEFAULT '[]',
    parser_version TEXT DEFAULT '',
    processed_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    recruiter_user_id INTEGER NOT NULL UNIQUE,
    industry TEXT NOT NULL DEFAULT '',
    website TEXT DEFAULT '',
    location TEXT DEFAULT '',
    description TEXT DEFAULT '',
    contact_details TEXT DEFAULT '',
    approval_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (recruiter_user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    role_type TEXT NOT NULL DEFAULT 'Full-Time',
    description TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    compensation TEXT DEFAULT '',
    required_skills_json TEXT NOT NULL DEFAULT '[]',
    eligibility_rules_json TEXT NOT NULL DEFAULT '{}',
    selection_stages_json TEXT NOT NULL DEFAULT '[]',
    application_start TEXT,
    application_deadline TEXT,
    drive_date TEXT,
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'pending_approval', 'published', 'closed', 'archived')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    job_id INTEGER NOT NULL,
    resume_id INTEGER,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'under_review', 'shortlisted', 'selected', 'rejected', 'withdrawn')),
    eligibility_snapshot_json TEXT NOT NULL DEFAULT '{}',
    similarity_score REAL,
    reviewer_notes TEXT DEFAULT '',
    applied_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (student_id, job_id),
    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE,
    FOREIGN KEY (resume_id) REFERENCES resumes (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS application_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    changed_by_user_id INTEGER,
    note TEXT DEFAULT '',
    changed_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications (id) ON DELETE CASCADE,
    FOREIGN KEY (changed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ai_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resume_id INTEGER,
    job_id INTEGER,
    analysis_type TEXT NOT NULL
        CHECK (analysis_type IN ('resume_parse', 'job_match', 'readiness', 'skill_gap')),
    result_json TEXT NOT NULL,
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
    FOREIGN KEY (resume_id) REFERENCES resumes (id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_user_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT 'Update',
    message TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'info',
    read_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (recipient_user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    timestamp TEXT NOT NULL,
    FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS mentor_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mentor_user_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    note TEXT NOT NULL,
    focus_area TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (mentor_user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_students_dept_batch ON students (department, batch_year);
CREATE INDEX IF NOT EXISTS idx_jobs_status_deadline ON jobs (status, application_deadline);
CREATE INDEX IF NOT EXISTS idx_applications_job ON applications (job_id);
CREATE INDEX IF NOT EXISTS idx_applications_student ON applications (student_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (recipient_user_id, read_at);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_events (timestamp DESC);
