"""Prioritized skill-gap analysis and curated learning guidance."""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable

from ai.resume_parser.skill_extractor import get_skill_category, normalize_skill_name

RECOMMENDATION_VERSION = "skill-gap-v1.2"

LEARNING_TOPICS: dict[str, dict[str, str]] = {
    "Python": {
        "focus": "Data structures, functions, OOP, file handling, and scripting mini-projects.",
        "practice": "Build a CLI expense tracker or REST API using Flask/FastAPI.",
        "estimated_effort": "2–3 weeks",
    },
    "SQL": {
        "focus": "Joins, GROUP BY, CTEs, subqueries, indexing, and query optimization.",
        "practice": "Solve 30 medium SQL problems covering e-commerce and HR schemas.",
        "estimated_effort": "1–2 weeks",
    },
    "JavaScript": {
        "focus": "ES6+, async/await, DOM manipulation, fetch API, and closures.",
        "practice": "Create an interactive dashboard consuming a public JSON API.",
        "estimated_effort": "2–3 weeks",
    },
    "React": {
        "focus": "Components, props/state, hooks, forms, routing, and API integration.",
        "practice": "Build a job tracker SPA with search, filters, and form validation.",
        "estimated_effort": "2–4 weeks",
    },
    "Node.js": {
        "focus": "Event loop, Express routing, middleware, JWT auth, and error handling.",
        "practice": "Ship a RESTful CRUD backend with validation and unit tests.",
        "estimated_effort": "2–3 weeks",
    },
    "Flask": {
        "focus": "Blueprints, request validation, SQLAlchemy/SQLite, auth, and REST APIs.",
        "practice": "Design a multi-role campus service API with pytest coverage.",
        "estimated_effort": "1–2 weeks",
    },
    "Machine Learning": {
        "focus": "Train/test splits, feature engineering, classification metrics, and overfitting control.",
        "practice": "Compare Logistic Regression and Random Forest with confusion matrix analysis.",
        "estimated_effort": "3–4 weeks",
    },
    "Scikit-learn": {
        "focus": "Pipelines, TfidfVectorizer, cross-validation, and evaluation metrics.",
        "practice": "Implement a text-similarity matcher and document error cases.",
        "estimated_effort": "1–2 weeks",
    },
    "Data Structures": {
        "focus": "Arrays, hash maps, linked lists, stacks/queues, trees, graphs, and DP.",
        "practice": "Complete 50 curated interview problems with time/space complexity notes.",
        "estimated_effort": "4–6 weeks",
    },
    "Algorithms": {
        "focus": "Sorting, binary search, greedy, recursion, BFS/DFS, and shortest paths.",
        "practice": "Time-box 2 problems daily and explain your approach aloud.",
        "estimated_effort": "4–6 weeks",
    },
    "Docker": {
        "focus": "Dockerfiles, multi-stage builds, images, volumes, and docker-compose.",
        "practice": "Containerize a frontend + Flask backend stack locally.",
        "estimated_effort": "1–2 weeks",
    },
    "AWS": {
        "focus": "IAM basics, S3 storage, EC2/Lightsail, RDS, and deployment security.",
        "practice": "Host a static site and API blueprint with environment secrets.",
        "estimated_effort": "2–4 weeks",
    },
    "Git": {
        "focus": "Branching, pull requests, rebase/merge conflicts, and clean commit history.",
        "practice": "Collaborate on a two-person repo using feature branches and code reviews.",
        "estimated_effort": "3–5 days",
    },
    "REST APIs": {
        "focus": "HTTP verbs, status codes, pagination, auth headers, and API contracts.",
        "practice": "Write an OpenAPI/Markdown doc for a multi-endpoint service.",
        "estimated_effort": "1 week",
    },
    "DBMS": {
        "focus": "Normalization (1NF–BCNF), ACID transactions, locks, and ER modelling.",
        "practice": "Draw an ER diagram and translate it to SQLite/PostgreSQL DDL.",
        "estimated_effort": "1–2 weeks",
    },
    "System Design": {
        "focus": "Caching, load balancing, queues, database scaling, and API reliability.",
        "practice": "Sketch architecture diagrams for a URL shortener and placement portal.",
        "estimated_effort": "2–4 weeks",
    },
    "Communication": {
        "focus": "Structured storytelling (STAR method), concise project walkthroughs, and Q&A.",
        "practice": "Record a 2-minute explanation of your strongest technical project.",
        "estimated_effort": "Ongoing",
    },
}


def recommend_skill_gaps(
    candidate_skills: Iterable[str] | None,
    required_skills: Iterable[str] | None,
    job_skill_sets: list[Iterable[str]] | None = None,
) -> dict[str, Any]:
    """Return prioritized missing skills with concrete learning topics and effort estimates."""
    cand_set = {
        normalize_skill_name(s).lower()
        for s in (candidate_skills or [])
        if normalize_skill_name(s)
    }

    demand_counter: Counter[str] = Counter()
    canonical_map: dict[str, str] = {}

    if job_skill_sets:
        for j_skills in job_skill_sets:
            seen_in_job: set[str] = set()
            for raw in j_skills:
                canonical = normalize_skill_name(raw)
                if not canonical:
                    continue
                key = canonical.lower()
                canonical_map[key] = canonical
                if key not in seen_in_job:
                    seen_in_job.add(key)
                    demand_counter[key] += 1
    else:
        for raw in required_skills or []:
            canonical = normalize_skill_name(raw)
            if not canonical:
                continue
            key = canonical.lower()
            canonical_map[key] = canonical
            demand_counter[key] += 1

    gaps: list[dict[str, Any]] = []
    strengths: list[str] = []

    for key, freq in demand_counter.most_common():
        name = canonical_map[key]
        if key in cand_set:
            strengths.append(name)
            continue
        info = LEARNING_TOPICS.get(
            name,
            {
                "focus": f"Core fundamentals, hands-on syntax/workflows, and best practices in {name}.",
                "practice": f"Add one small project or lab task demonstrating {name} clearly on your resume.",
                "estimated_effort": "1–2 weeks",
            },
        )
        priority = "High" if freq >= 2 or len(gaps) < 3 else "Medium"
        gaps.append(
            {
                "skill": name,
                "category": get_skill_category(name),
                "demand_count": freq,
                "priority": priority,
                "learning_focus": info["focus"],
                "recommended_practice": info["practice"],
                "estimated_effort": info["estimated_effort"],
            }
        )

    return {
        "strengths": sorted(set(strengths)),
        "skill_gaps": gaps,
        "gap_count": len(gaps),
        "summary": (
            f"Identified {len(gaps)} priority skill gap(s) across the target requirements. "
            "Focus on High priority skills first to strengthen your alignment."
            if gaps
            else "Great coverage! Your listed skills already cover all target requirements provided."
        ),
        "model_version": RECOMMENDATION_VERSION,
    }


def build_career_plan(
    candidate_skills: Iterable[str] | None,
    job_skill_sets: list[Iterable[str]] | None,
    readiness_score: int,
) -> dict[str, Any]:
    """Build an explainable 30/60/90-day plan from profile and market signals."""
    gap_result = recommend_skill_gaps(candidate_skills, job_skill_sets=job_skill_sets)
    top_gaps = gap_result["skill_gaps"][:4]

    first_phase = [
        {
            "action": f"Build a focused demonstration of {item['skill']}",
            "output": item["recommended_practice"],
            "effort": item["estimated_effort"],
        }
        for item in top_gaps[:2]
    ] or [{"action": "Strengthen two portfolio projects", "output": "Document measurable outcomes and architecture", "effort": "2 weeks"}]

    second_phase = [
        {
            "action": f"Add {item['skill']} evidence to your profile",
            "output": item["learning_focus"],
            "effort": item["estimated_effort"],
        }
        for item in top_gaps[2:] 
    ] or [{"action": "Prepare structured interview stories", "output": "Create 5 STAR-format project stories", "effort": "1 week"}]

    interview_focus = "resume refinement and technical fundamentals"
    if readiness_score >= 75:
        interview_focus = "company-specific interview preparation and portfolio polish"
    elif readiness_score < 55:
        interview_focus = "core skill rebuilding, assessment practice, and profile completion"

    return {
        "plan_version": "career-plan-v1.0",
        "readiness_score": readiness_score,
        "positioning": gap_result["strengths"][:5],
        "target_gaps": [item["skill"] for item in top_gaps],
        "phases": [
            {"period": "Next 30 days", "objective": "Close the highest-impact gaps", "actions": first_phase},
            {"period": "Days 31-60", "objective": "Convert learning into visible evidence", "actions": second_phase},
            {"period": "Days 61-90", "objective": interview_focus, "actions": [{"action": "Run a weekly mock interview loop", "output": "Track communication, correctness, and time-to-solution", "effort": "Ongoing"}]},
        ],
        "summary": f"Prioritize {len(top_gaps)} market-visible skill gap(s) from active placement demand. Readiness is {readiness_score}/100.",
    }
