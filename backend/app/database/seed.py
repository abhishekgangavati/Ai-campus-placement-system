"""Realistic demo seed data for the AI-Based Campus Placement Management System."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from app.database.db import utc_now_iso
from app.services.ai_client import skill_category
from app.services.auth_service import hash_password


def seed_database(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
    if existing_users > 0:
        conn.close()
        return

    now = utc_now_iso()
    today = datetime.now(timezone.utc)
    def date_offset(days: int) -> str:
        return (today + timedelta(days=days)).strftime("%Y-%m-%d")

    pw_student = hash_password("Student@123")
    pw_recruiter = hash_password("Recruiter@123")
    pw_admin = hash_password("Admin@123")
    pw_mentor = hash_password("Mentor@123")

    # Core accounts
    def insert_user(name: str, email: str, pw_hash: str, role: str) -> int:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, status, created_at) VALUES (?, ?, ?, ?, 'active', ?)",
            (name, email, pw_hash, role, now),
        )
        return cur.lastrowid

    admin_id = insert_user("Dr. Ananya Deshmukh", "admin@campus.edu", pw_admin, "admin")
    mentor_id = insert_user("Prof. Raghavendra Rao", "mentor@campus.edu", pw_mentor, "mentor")

    rec1_id = insert_user("Priya Nair", "recruiter@verdanttech.in", pw_recruiter, "recruiter")
    rec2_id = insert_user("Vikram Mehta", "talent@meridiancloud.in", pw_recruiter, "recruiter")
    rec3_id = insert_user("Sneha Kulkarni", "careers@bharatfin.in", pw_recruiter, "recruiter")
    rec4_id = insert_user("Arjun Subramanian", "hr@kaverianalytics.in", pw_recruiter, "recruiter")

    # Companies
    def insert_company(name, r_id, industry, website, loc, desc, contact, status="approved") -> int:
        cur = conn.execute(
            """
            INSERT INTO companies (company_name, recruiter_user_id, industry, website, location, description,
                                   contact_details, approval_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, r_id, industry, website, loc, desc, contact, status, now, now),
        )
        return cur.lastrowid

    c1 = insert_company(
        "Verdant Tech Systems", rec1_id, "Software & Product Engineering", "https://verdanttech.example",
        "Bengaluru, KA",
        "Product engineering company building sustainable enterprise SaaS and developer productivity platforms.",
        "campus@verdanttech.example | +91 80 4123 8900", "approved",
    )
    c2 = insert_company(
        "Meridian Cloud Labs", rec2_id, "Cloud Infrastructure & DevOps", "https://meridiancloud.example",
        "Hyderabad, TS",
        "Cloud-native platform provider specializing in multi-region Kubernetes orchestration and observability.",
        "university@meridiancloud.example | +91 40 6789 2210", "approved",
    )
    c3 = insert_company(
        "BharatFin Solutions", rec3_id, "FinTech & Digital Payments", "https://bharatfin.example",
        "Mumbai, MH",
        "High-throughput payment rails, merchant analytics, and fraud detection engineering teams.",
        "hiring@bharatfin.example | +91 22 4001 5540", "approved",
    )
    c4 = insert_company(
        "Kaveri Analytics", rec4_id, "Data Science & AI Consulting", "https://kaverianalytics.example",
        "Pune, MH",
        "Applied analytics consultancy helping healthcare and retail enterprises deploy responsible ML workflows.",
        "talent@kaverianalytics.example | +91 20 5588 3311", "pending",
    )

    # Students
    demo_students = [
        {
            "name": "Aarav Sharma", "email": "student@campus.edu", "usn": "1BG23CS001",
            "dept": "CSE", "batch": 2027, "cgpa": 8.64, "backlogs": 0, "phone": "+91 98450 11223",
            "bio": "Final-year CSE student passionate about Python backend APIs, applied NLP, and clean web interfaces.",
            "skills": ["Python", "Flask", "SQL", "JavaScript", "HTML", "CSS", "Git", "REST APIs", "Scikit-learn", "Data Structures"],
            "projects": [
                {"title": "Campus Placement Analytics Portal", "tech": "Flask, SQLite, Chart.js", "summary": "Built role-based recruitment tracking with automated eligibility verification."},
                {"title": "Resume Skill Extractor", "tech": "Python, TF-IDF, NLP", "summary": "Extracted structured technical skills and matched them against job descriptions."},
            ],
            "internships": [
                {"company": "CivicGrid Labs", "role": "Software Engineering Intern", "duration": "May–Jul 2026", "summary": "Developed REST endpoints and reduced SQL report latency by 35%."},
            ],
            "certifications": [
                {"title": "AWS Academy Cloud Foundations", "issuer": "Amazon Web Services", "year": "2026"},
            ],
            "resume_text": (
                "Aarav Sharma. B.E. Computer Science, CGPA 8.64. Skills: Python, Flask, SQL, JavaScript, HTML5, CSS3, "
                "Git, GitHub, REST APIs, Scikit-learn, Pandas, Data Structures, Algorithms, DBMS, OOP. "
                "Projects: Built a Campus Placement Analytics Portal using Python Flask, SQLite, Chart.js, and REST APIs. "
                "Created an NLP Resume Skill Extractor using TF-IDF cosine similarity and Scikit-learn. "
                "Internship: Software Engineering Intern at CivicGrid Labs optimizing PostgreSQL/SQL queries."
            ),
            "resume_name": "Aarav_Sharma_CSE_2027.pdf",
        },
        {
            "name": "Diya Menon", "email": "diya.menon@campus.edu", "usn": "1BG23CS014",
            "dept": "CSE", "batch": 2027, "cgpa": 9.12, "backlogs": 0, "phone": "+91 98451 22334",
            "bio": "Aspiring ML engineer focused on tabular modeling, NLP, and reproducible Python pipelines.",
            "skills": ["Python", "Machine Learning", "NLP", "Scikit-learn", "Pandas", "NumPy", "SQL", "PostgreSQL", "Docker", "Git"],
            "projects": [
                {"title": "Support Ticket Classifier", "tech": "Python, Scikit-learn, TF-IDF", "summary": "Achieved 0.89 F1 on held-out routing dataset with error analysis."},
                {"title": "Placement Insights Notebook", "tech": "Pandas, Matplotlib", "summary": "Analyzed department-level skill supply vs industry requirements."},
            ],
            "internships": [
                {"company": "Neev AI Studio", "role": "Data Science Intern", "duration": "Jun–Aug 2026", "summary": "Implemented data cleaning checks and evaluation dashboards."},
            ],
            "certifications": [
                {"title": "Machine Learning Specialization", "issuer": "DeepLearning.AI", "year": "2025"},
            ],
            "resume_text": (
                "Diya Menon. CSE, CGPA 9.12. Python, Machine Learning, NLP, Scikit-learn, Pandas, NumPy, SQL, PostgreSQL, "
                "Docker, Git, Statistics, Data Analysis, Deep Learning. Internship at Neev AI Studio."
            ),
            "resume_name": "Diya_Menon_ML_Resume.pdf",
        },
        {
            "name": "Karthik Reddy", "email": "karthik.reddy@campus.edu", "usn": "1BG23IS022",
            "dept": "ISE", "batch": 2027, "cgpa": 7.85, "backlogs": 0, "phone": "+91 98452 33445",
            "bio": "Full-stack builder working with React, Node.js, and responsive CSS.",
            "skills": ["JavaScript", "TypeScript", "React", "Node.js", "Express.js", "MongoDB", "HTML", "CSS", "Git", "REST APIs"],
            "projects": [
                {"title": "Event Desk Manager", "tech": "React, Node.js, MongoDB", "summary": "Coordinated campus hackathon registrations for 400+ students."},
                {"title": "Study Planner UI", "tech": "HTML, CSS, JavaScript", "summary": "Accessible offline-friendly semester planner."},
            ],
            "internships": [],
            "certifications": [
                {"title": "Meta Front-End Developer", "issuer": "Coursera", "year": "2025"},
            ],
            "resume_text": "Karthik Reddy, ISE, CGPA 7.85. JavaScript, TypeScript, React, Node.js, Express, MongoDB, HTML5, CSS3, REST APIs, Git.",
            "resume_name": "Karthik_Reddy_FullStack.pdf",
        },
        {
            "name": "Ananya Iyer", "email": "ananya.iyer@campus.edu", "usn": "1BG23EC009",
            "dept": "ECE", "batch": 2027, "cgpa": 8.21, "backlogs": 0, "phone": "+91 98453 44556",
            "bio": "ECE undergraduate bridging embedded software with cloud data pipelines.",
            "skills": ["C", "C++", "Python", "Embedded Systems", "Linux", "Git", "SQL", "Communication", "MATLAB"],
            "projects": [
                {"title": "Smart Campus Energy Monitor", "tech": "ESP32, Python, SQLite", "summary": "Collected live power telemetry across lab blocks."},
            ],
            "internships": [
                {"company": "Deccan Instruments", "role": "Firmware Intern", "duration": "May–Jun 2026", "summary": "Wrote C test harnesses for sensor calibration."},
            ],
            "certifications": [],
            "resume_text": "Ananya Iyer, ECE, CGPA 8.21. C, C++, Python, Embedded Systems, MATLAB, Linux, SQL, Git, Communication.",
            "resume_name": "Ananya_Iyer_ECE.pdf",
        },
        {
            "name": "Rohan Verma", "email": "rohan.verma@campus.edu", "usn": "1BG23CS041",
            "dept": "CSE", "batch": 2027, "cgpa": 6.45, "backlogs": 1, "phone": "+91 98454 55667",
            "bio": "Learning Java backend development and strengthening core DSA fundamentals.",
            "skills": ["Java", "OOP", "SQL", "MySQL", "HTML", "CSS"],
            "projects": [
                {"title": "Library Book Tracker", "tech": "Java, MySQL", "summary": "Desktop CRUD tool for tracking department books."},
            ],
            "internships": [],
            "certifications": [],
            "resume_text": "Rohan Verma, CSE, CGPA 6.45, 1 active backlog. Java, OOP, SQL, MySQL, HTML, CSS.",
            "resume_name": "Rohan_Verma_CV.pdf",
        },
        {
            "name": "Meera Joshi", "email": "meera.joshi@campus.edu", "usn": "1BG23DS007",
            "dept": "Data Science", "batch": 2027, "cgpa": 8.95, "backlogs": 0, "phone": "+91 98455 66778",
            "bio": "Data Science student focused on SQL analytics, Power BI storytelling, and Python modeling.",
            "skills": ["Python", "SQL", "Pandas", "NumPy", "Data Analysis", "Data Visualization", "Power BI", "Excel", "Statistics", "Scikit-learn"],
            "projects": [
                {"title": "Retail Churn Cohort Study", "tech": "Python, SQL, Power BI", "summary": "Built interactive executive cohort retention visuals."},
                {"title": "Transit Delay Analysis", "tech": "Pandas, Statistics", "summary": "Identified peak-hour bottlenecks from public transit feeds."},
            ],
            "internships": [
                {"company": "MetricPulse", "role": "Analytics Intern", "duration": "Jun–Aug 2026", "summary": "Automated weekly KPI summaries with Python and SQL."},
            ],
            "certifications": [
                {"title": "Google Data Analytics Certificate", "issuer": "Google", "year": "2026"},
            ],
            "resume_text": "Meera Joshi, Data Science, CGPA 8.95. Python, SQL, Pandas, NumPy, Power BI, Excel, Statistics, Data Analysis, Scikit-learn.",
            "resume_name": "Meera_Joshi_Analytics.pdf",
        },
        {
            "name": "Siddharth Rao", "email": "siddharth.rao@campus.edu", "usn": "1BG23ME018",
            "dept": "ME", "batch": 2027, "cgpa": 7.52, "backlogs": 0, "phone": "+91 98456 77889",
            "bio": "Mechanical engineering student exploring CAD automation and Python data workflows.",
            "skills": ["CAD", "MATLAB", "Python", "Excel", "Teamwork", "Communication", "Problem Solving"],
            "projects": [
                {"title": "EV Thermal Enclosure Study", "tech": "CAD, MATLAB", "summary": "Simulated passive cooling fin geometry."},
            ],
            "internships": [],
            "certifications": [],
            "resume_text": "Siddharth Rao, ME, CGPA 7.52. AutoCAD, SolidWorks, MATLAB, Python, Excel, Teamwork, Communication.",
            "resume_name": "Siddharth_Rao_ME.pdf",
        },
        {
            "name": "Neha Patil", "email": "neha.patil@campus.edu", "usn": "1BG23AI011",
            "dept": "AI & ML", "batch": 2027, "cgpa": 8.48, "backlogs": 0, "phone": "+91 98457 88990",
            "bio": "AI & ML student interested in MLOps, Docker, AWS, and scalable inference APIs.",
            "skills": ["Python", "Flask", "Machine Learning", "Docker", "AWS", "Linux", "Git", "SQL", "REST APIs", "CI/CD"],
            "projects": [
                {"title": "Containerized Sentiment API", "tech": "Flask, Docker, Scikit-learn", "summary": "Packaged REST service with pytest suite and CI checks."},
                {"title": "Campus FAQ Assistant", "tech": "Python, NLP, TF-IDF", "summary": "Indexed placement handbooks for instant keyword search."},
            ],
            "internships": [
                {"company": "SkyScale Systems", "role": "Cloud Intern", "duration": "May–Jul 2026", "summary": "Built GitHub Actions deployment workflows on AWS."},
            ],
            "certifications": [
                {"title": "AWS Certified Cloud Practitioner", "issuer": "Amazon Web Services", "year": "2026"},
            ],
            "resume_text": "Neha Patil, AI & ML, CGPA 8.48. Python, Flask, Machine Learning, Docker, AWS, Linux, Git, SQL, REST APIs, CI/CD.",
            "resume_name": "Neha_Patil_MLOps.pdf",
        },
    ]

    student_ids: list[tuple[int, int]] = []  # (student_id, user_id)
    for idx, st in enumerate(demo_students):
        u_id = insert_user(st["name"], st["email"], pw_student, "student")
        cur = conn.execute(
            """
            INSERT INTO students (user_id, usn, department, batch_year, cgpa, backlog_count, phone, bio,
                                  projects_json, internships_json, certifications_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                u_id, st["usn"], st["dept"], st["batch"], st["cgpa"], st["backlogs"],
                st["phone"], st["bio"], json.dumps(st["projects"]), json.dumps(st["internships"]),
                json.dumps(st["certifications"]), now,
            ),
        )
        sid = cur.lastrowid
        student_ids.append((sid, u_id))

        for sk in st["skills"]:
            conn.execute(
                """
                INSERT OR IGNORE INTO student_skills (student_id, skill_name, category, proficiency, source, created_at)
                VALUES (?, ?, ?, 'Intermediate', 'manual', ?)
                """,
                (sid, sk, skill_category(sk), now),
            )

        conn.execute(
            """
            INSERT INTO resumes (student_id, original_filename, secure_file_key, file_type, file_size_bytes,
                                 upload_time, processing_status, extracted_text, extracted_skills_json,
                                 parse_warnings_json, parser_version, processed_at, is_active)
            VALUES (?, ?, ?, 'pdf', ?, ?, 'parsed', ?, ?, '[]', 'resume-parser-v1.2', ?, 1)
            """,
            (
                sid, st["resume_name"], f"demo-seed-{idx+1}.pdf", 184320 + idx * 10240,
                now, st["resume_text"], json.dumps(st["skills"]), now,
            ),
        )

    # Placement Drives
    def insert_job(company_id, title, role_type, desc, loc, comp, req_skills, rules, stages, d_start, d_end, d_drive, status="published") -> int:
        cur = conn.execute(
            """
            INSERT INTO jobs (company_id, title, role_type, description, location, compensation,
                              required_skills_json, eligibility_rules_json, selection_stages_json,
                              application_start, application_deadline, drive_date, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                company_id, title, role_type, desc, loc, comp, json.dumps(req_skills),
                json.dumps(rules), json.dumps(stages), d_start, d_end, d_drive, status, now, now,
            ),
        )
        return cur.lastrowid

    j1 = insert_job(
        c1, "Software Engineer — Backend", "Full-Time",
        "Join our platform team to design scalable Python Flask REST APIs, relational SQL schemas, automated tests, and clean frontend integrations for enterprise customers.",
        "Bengaluru / Hybrid", "9.5 – 12.0 LPA",
        ["Python", "Flask", "SQL", "REST APIs", "Git", "Data Structures", "DBMS"],
        {"allowed_branches": ["CSE", "ISE", "AI & ML", "Data Science"], "min_cgpa": 7.0, "max_backlogs": 0, "allowed_batches": [2027]},
        ["Online Assessment", "Technical Interview I", "System Design / HR"],
        date_offset(-10), date_offset(25), date_offset(32), "published",
    )
    j2 = insert_job(
        c1, "Full-Stack Developer Intern", "Internship",
        "Work alongside product engineers building responsive HTML, CSS, JavaScript, and React interfaces backed by Node.js or Flask APIs. PPO opportunity based on internship review.",
        "Bengaluru", "₹35,000 / month",
        ["JavaScript", "HTML", "CSS", "React", "Node.js", "REST APIs", "Git"],
        {"allowed_branches": ["CSE", "ISE", "ECE", "AI & ML"], "min_cgpa": 6.8, "max_backlogs": 0, "allowed_batches": [2027]},
        ["Portfolio Review", "Coding Round", "Team Interview"],
        date_offset(-7), date_offset(30), date_offset(38), "published",
    )
    j3 = insert_job(
        c2, "Cloud & DevOps Associate", "Full-Time",
        "Help operate Linux production infrastructure, Docker container builds, CI/CD pipelines, and AWS cloud services with strong emphasis on reliability and security.",
        "Hyderabad / Hybrid", "10.0 – 13.5 LPA",
        ["Linux", "Docker", "AWS", "Git", "CI/CD", "Python", "Computer Networks"],
        {"allowed_branches": ["CSE", "ISE", "ECE", "AI & ML"], "min_cgpa": 7.2, "max_backlogs": 0, "allowed_batches": [2027]},
        ["Aptitude & Linux Quiz", "Technical Interview", "HR Discussion"],
        date_offset(-5), date_offset(20), date_offset(28), "published",
    )
    j4 = insert_job(
        c3, "Data & ML Analyst", "Full-Time",
        "Analyze payment trends, build transparent SQL reporting pipelines, evaluate scikit-learn classification models using precision/recall/F1, and present insights to product leads.",
        "Mumbai / Remote", "8.5 – 11.5 LPA",
        ["Python", "SQL", "Pandas", "Scikit-learn", "Machine Learning", "Statistics", "Data Visualization"],
        {"allowed_branches": ["CSE", "ISE", "AI & ML", "Data Science"], "min_cgpa": 7.5, "max_backlogs": 0, "allowed_batches": [2027]},
        ["SQL & Stats Assessment", "Case Study Interview", "Final Round"],
        date_offset(-12), date_offset(18), date_offset(26), "published",
    )
    j5 = insert_job(
        c3, "Graduate Engineer Trainee", "Full-Time",
        "Open across engineering branches! Rotate across QA automation, SQL support, stakeholder communication, and operations analytics with structured mentorship.",
        "Pune / Mumbai", "6.0 – 7.5 LPA",
        ["SQL", "Python", "Excel", "Communication", "Problem Solving"],
        {"allowed_branches": ["ALL"], "min_cgpa": 6.5, "max_backlogs": 1, "allowed_batches": [2027]},
        ["Aptitude Test", "Group Discussion", "Personal Interview"],
        date_offset(-3), date_offset(40), date_offset(48), "published",
    )
    j6 = insert_job(
        c4, "Junior Applied AI Engineer", "Full-Time",
        "Assist in building NLP extraction and document retrieval pipelines with strong evaluation hygiene and client communication.",
        "Pune", "9.0 – 11.0 LPA",
        ["Python", "NLP", "Machine Learning", "Scikit-learn", "SQL", "Flask"],
        {"allowed_branches": ["CSE", "AI & ML", "Data Science"], "min_cgpa": 7.5, "max_backlogs": 0, "allowed_batches": [2027]},
        ["Take-Home Task", "Technical Interview"],
        date_offset(0), date_offset(45), date_offset(55), "pending_approval",
    )

    # Seed realistic applications & history
    seeded_apps = [
        (student_ids[0][0], j1, "shortlisted", 91.4, "Strong Python/Flask alignment; invite to Technical Round."),
        (student_ids[1][0], j1, "selected", 78.2, "Offer extended after strong systems & SQL round."),
        (student_ids[7][0], j1, "under_review", 74.6, "Reviewing cloud internship experience."),
        (student_ids[0][0], j4, "submitted", 62.5, ""),
        (student_ids[1][0], j4, "shortlisted", 88.9, "Excellent ML evaluation background."),
        (student_ids[5][0], j4, "selected", 92.3, "Confirmed offer — strong SQL + Power BI portfolio."),
        (student_ids[2][0], j2, "shortlisted", 94.1, "Great React/Node portfolio."),
        (student_ids[7][0], j3, "selected", 95.0, "Outstanding AWS & Docker experience."),
        (student_ids[3][0], j3, "under_review", 46.8, "Good Linux fundamentals; review networking basics."),
        (student_ids[6][0], j5, "shortlisted", 76.4, "Clear communication and Excel skills."),
        (student_ids[4][0], j5, "submitted", 58.2, ""),
    ]

    for sid, jid, st_status, score, note in seeded_apps:
        rrow = conn.execute("SELECT id FROM resumes WHERE student_id = ? LIMIT 1", (sid,)).fetchone()
        rid = rrow["id"] if rrow else None
        cur = conn.execute(
            """
            INSERT INTO applications (student_id, job_id, resume_id, status, eligibility_snapshot_json,
                                      similarity_score, reviewer_notes, applied_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sid, jid, rid, st_status, json.dumps({"eligible": True, "reasons": []}), score, note, now, now),
        )
        aid = cur.lastrowid
        conn.execute(
            """
            INSERT INTO application_status_history (application_id, old_status, new_status, changed_by_user_id, note, changed_at)
            VALUES (?, NULL, ?, ?, ?, ?)
            """,
            (aid, st_status, admin_id, note or "Application submitted and verified.", now),
        )

    # Mentor guidance notes
    conn.execute(
        "INSERT INTO mentor_notes (mentor_user_id, student_id, note, focus_area, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            mentor_id, student_ids[0][0],
            "Strong backend profile! Consider adding Docker basics and practicing 10 medium graph/DP problems before Verdant Tech interviews.",
            "System & DevOps Readiness", now,
        ),
    )
    conn.execute(
        "INSERT INTO mentor_notes (mentor_user_id, student_id, note, focus_area, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            mentor_id, student_ids[4][0],
            "Focus on clearing the active backlog and building one full-stack mini-project with SQL + REST APIs to widen drive eligibility.",
            "Academic & Project Foundations", now,
        ),
    )

    # Notifications
    conn.execute(
        "INSERT INTO notifications (recipient_user_id, title, message, category, created_at) VALUES (?, ?, ?, ?, ?)",
        (student_ids[0][1], "Shortlisted: Software Engineer — Backend", "You have been shortlisted by Verdant Tech Systems. Check your Applications tab for next steps.", "status", now),
    )
    conn.execute(
        "INSERT INTO notifications (recipient_user_id, title, message, category, created_at) VALUES (?, ?, ?, ?, ?)",
        (student_ids[0][1], "New Mentor Guidance", "Prof. Raghavendra Rao shared a note on System & DevOps Readiness.", "mentor", now),
    )
    conn.execute(
        "INSERT INTO notifications (recipient_user_id, title, message, category, created_at) VALUES (?, ?, ?, ?, ?)",
        (rec1_id, "Drive Active: Software Engineer — Backend", "3 eligible candidates have applied to your drive. Review AI-assisted skill matches in your portal.", "application", now),
    )
    conn.execute(
        "INSERT INTO notifications (recipient_user_id, title, message, category, created_at) VALUES (?, ?, ?, ?, ?)",
        (admin_id, "1 Company & 1 Drive Pending Approval", "Kaveri Analytics and their Junior Applied AI Engineer drive are awaiting placement officer review.", "info", now),
    )

    # Audit events
    conn.execute(
        "INSERT INTO audit_events (actor_user_id, action, target_type, target_id, details_json, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
        (admin_id, "system.seed", "database", "initial", json.dumps({"students": len(demo_students), "companies": 4, "drives": 6}), now),
    )
    conn.execute(
        "INSERT INTO audit_events (actor_user_id, action, target_type, target_id, details_json, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
        (rec1_id, "application.status_change", "application", "1", json.dumps({"new_status": "shortlisted", "job": "Software Engineer — Backend"}), now),
    )

    conn.commit()
    conn.close()
