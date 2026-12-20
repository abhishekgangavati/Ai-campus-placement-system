"""Adapter calling the independent `ai/` package (in-process or via HTTP microservice)."""

from __future__ import annotations

import logging
import sys
import urllib.error
import urllib.request
import json
from pathlib import Path
from typing import Any, Iterable

from flask import current_app

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _post_json(url: str, payload: dict[str, Any], timeout: int = 8) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def analyze_resume(file_path: str, file_type: str | None = None) -> dict[str, Any]:
    ai_url = current_app.config.get("AI_SERVICE_URL", "")
    if ai_url:
        try:
            return _post_json(
                f"{ai_url.rstrip('/')}/ai/resume/parse",
                {"file_path": file_path, "file_type": file_type},
            )
        except Exception as exc:
            logger.warning("Remote AI service failed (%s); falling back to local module.", exc)

    from ai.resume_parser.extract_text import parse_resume_file
    from ai.resume_parser.skill_extractor import extract_skills

    result = parse_resume_file(file_path, original_ext=file_type)
    if result["status"] == "parsed":
        skills_info = extract_skills(result["extracted_text"])
        result["extracted_skills"] = skills_info["skills"]
        result["skill_details"] = skills_info["skill_details"]
        result["skill_categories"] = skills_info["categories"]
    else:
        result["extracted_skills"] = []
        result["skill_details"] = []
        result["skill_categories"] = {}
    return result


def match_job(
    candidate_skills: Iterable[str],
    resume_text: str,
    job_required_skills: Iterable[str],
    job_description: str,
    job_title: str = "",
) -> dict[str, Any]:
    payload = {
        "candidate_skills": list(candidate_skills),
        "resume_text": resume_text or "",
        "job_required_skills": list(job_required_skills),
        "job_description": job_description or "",
        "job_title": job_title or "",
    }
    ai_url = current_app.config.get("AI_SERVICE_URL", "")
    if ai_url:
        try:
            return _post_json(f"{ai_url.rstrip('/')}/ai/match/job", payload)
        except Exception as exc:
            logger.warning("Remote AI matcher failed (%s); falling back to local module.", exc)

    from ai.job_matching.similarity import match_candidate_to_job

    return match_candidate_to_job(**payload)


def readiness_estimate(features: dict[str, Any]) -> dict[str, Any]:
    ai_url = current_app.config.get("AI_SERVICE_URL", "")
    if ai_url:
        try:
            return _post_json(f"{ai_url.rstrip('/')}/ai/predict/readiness", {"features": features})
        except Exception as exc:
            logger.warning("Remote AI readiness failed (%s); falling back to local module.", exc)

    from ai.placement_prediction.predict import predict_readiness

    return predict_readiness(features)


def skill_gap_analysis(
    candidate_skills: Iterable[str],
    required_skills: Iterable[str] | None = None,
    job_skill_sets: list[Iterable[str]] | None = None,
) -> dict[str, Any]:
    payload = {
        "candidate_skills": list(candidate_skills),
        "required_skills": list(required_skills or []),
        "job_skill_sets": [list(s) for s in job_skill_sets] if job_skill_sets else None,
    }
    ai_url = current_app.config.get("AI_SERVICE_URL", "")
    if ai_url:
        try:
            return _post_json(f"{ai_url.rstrip('/')}/ai/recommend/skill-gap", payload)
        except Exception as exc:
            logger.warning("Remote AI skill-gap failed (%s); falling back to local module.", exc)

    from ai.recommendations.skill_gap import recommend_skill_gaps

    return recommend_skill_gaps(**payload)


def career_plan(candidate_skills: Iterable[str], job_skill_sets: list[Iterable[str]], readiness_score: int) -> dict[str, Any]:
    ai_url = current_app.config.get("AI_SERVICE_URL", "")
    payload = {
        "candidate_skills": list(candidate_skills),
        "job_skill_sets": [list(skills) for skills in job_skill_sets],
        "readiness_score": readiness_score,
    }
    if ai_url:
        try:
            return _post_json(f"{ai_url.rstrip('/')}/ai/recommend/career-plan", payload)
        except Exception as exc:
            logger.warning("Remote AI career-plan service failed (%s); falling back to local module.", exc)

    from ai.recommendations.skill_gap import build_career_plan

    return build_career_plan(**payload)


def normalize_skill(raw: str) -> str:
    from ai.resume_parser.skill_extractor import get_skill_category, normalize_skill_name

    name = normalize_skill_name(raw)
    return name


def skill_category(raw: str) -> str:
    from ai.resume_parser.skill_extractor import get_skill_category

    return get_skill_category(raw)
