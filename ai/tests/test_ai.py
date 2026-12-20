"""Unit tests for the independent AI parsing, matching, readiness, and skill-gap modules."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.job_matching.similarity import match_candidate_to_job
from ai.placement_prediction.predict import predict_readiness
from ai.recommendations.skill_gap import recommend_skill_gaps
from ai.resume_parser.extract_text import parse_resume_file
from ai.resume_parser.skill_extractor import extract_skills, normalize_skill_name


def test_skill_extraction_and_normalization():
    text = "Experienced in Python, Flask, REST APIs, PostgreSQL, JS, sklearn, Docker, and Git."
    res = extract_skills(text)
    skills = set(res["skills"])
    assert {"Python", "Flask", "REST APIs", "PostgreSQL", "Scikit-learn", "Docker", "Git"}.issubset(skills)
    assert normalize_skill_name("postgres") == "PostgreSQL"
    assert normalize_skill_name("sklearn") == "Scikit-learn"


def test_resume_parse_txt_and_unsupported(tmp_path: Path):
    txt_file = tmp_path / "sample.txt"
    txt_file.write_text("Aarav Sharma. Skills: Python, SQL, Flask, Git. CGPA: 8.5", encoding="utf-8")
    parsed = parse_resume_file(txt_file)
    assert parsed["status"] == "parsed"
    assert "Python" in parsed["extracted_text"]
    assert parsed["sections"]["cgpa_hints"] == ["8.5"]

    bad_file = tmp_path / "sample.xyz"
    bad_file.write_text("hello", encoding="utf-8")
    res = parse_resume_file(bad_file)
    assert res["status"] == "unsupported"


def test_job_matching_returns_transparent_similarity():
    match = match_candidate_to_job(
        candidate_skills=["Python", "Flask", "SQL", "Git"],
        resume_text="Built REST APIs with Python Flask and SQL databases.",
        job_required_skills=["Python", "Flask", "SQL", "Docker", "AWS"],
        job_description="Backend engineer building Python Flask REST APIs deployed on Docker and AWS.",
        job_title="Backend Engineer",
    )
    assert 0 <= match["similarity_score"] <= 100
    assert set(match["matched_skills"]) == {"Python", "Flask", "SQL"}
    assert set(match["missing_skills"]) == {"Docker", "AWS"}
    assert "not hiring probability" in match["score_label"].lower()


def test_readiness_uses_transparent_checklist_without_model(tmp_path: Path):
    result = predict_readiness(
        {
            "cgpa": 8.2,
            "backlog_count": 0,
            "skill_count": 7,
            "project_count": 2,
            "internship_count": 1,
            "certification_count": 1,
            "has_resume": True,
        },
        artifact_path=tmp_path / "missing_model.pkl",
    )
    assert result["mode"] == "transparent_checklist"
    assert result["model_available"] is False
    assert result["readiness_score"] == 100


def test_skill_gap_prioritizes_high_demand_missing_skills():
    result = recommend_skill_gaps(
        candidate_skills=["Python", "SQL"],
        required_skills=[],
        job_skill_sets=[
            ["Python", "SQL", "Docker", "AWS"],
            ["Python", "Docker", "React"],
            ["SQL", "Docker", "Git"],
        ],
    )
    assert result["skill_gaps"][0]["skill"] == "Docker"
    assert result["skill_gaps"][0]["demand_count"] == 3
    assert result["skill_gaps"][0]["priority"] == "High"
