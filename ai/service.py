"""Standalone AI/ML Microservice (Flask) matching the proposed PRD interface.

Endpoints:
  GET  /ai/health
  POST /ai/resume/parse
  POST /ai/resume/skills
  POST /ai/match/job
  POST /ai/predict/readiness
  POST /ai/recommend/skill-gap
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai import AI_PACKAGE_VERSION
from ai.job_matching.similarity import match_candidate_to_job
from ai.placement_prediction.predict import predict_readiness
from ai.recommendations.skill_gap import recommend_skill_gaps
from ai.resume_parser.extract_text import parse_resume_file
from ai.resume_parser.skill_extractor import extract_skills, list_supported_skills


def create_ai_app() -> Flask:
    app = Flask(__name__)

    @app.get("/ai/health")
    def health():
        return jsonify({"status": "ok", "service": "campus-placement-ai", "version": AI_PACKAGE_VERSION})

    @app.get("/ai/skills/taxonomy")
    def taxonomy():
        return jsonify({"categories": list_supported_skills()})

    @app.post("/ai/resume/parse")
    def resume_parse():
        data = request.get_json(silent=True) or {}
        file_path = data.get("file_path")
        original_ext = data.get("file_type")
        if not file_path:
            return jsonify({"error": "file_path is required"}), 400
        result = parse_resume_file(file_path, original_ext=original_ext)
        if result["status"] == "parsed":
            skills_info = extract_skills(result["extracted_text"])
            result["extracted_skills"] = skills_info["skills"]
            result["skill_details"] = skills_info["skill_details"]
            result["skill_categories"] = skills_info["categories"]
        else:
            result["extracted_skills"] = []
            result["skill_details"] = []
            result["skill_categories"] = {}
        return jsonify(result)

    @app.post("/ai/resume/skills")
    def resume_skills():
        data = request.get_json(silent=True) or {}
        text = data.get("text", "")
        return jsonify(extract_skills(text))

    @app.post("/ai/match/job")
    def match_job():
        data = request.get_json(silent=True) or {}
        result = match_candidate_to_job(
            candidate_skills=data.get("candidate_skills") or [],
            resume_text=data.get("resume_text") or "",
            job_required_skills=data.get("job_required_skills") or [],
            job_description=data.get("job_description") or "",
            job_title=data.get("job_title") or "",
        )
        return jsonify(result)

    @app.post("/ai/predict/readiness")
    def readiness():
        data = request.get_json(silent=True) or {}
        return jsonify(predict_readiness(data.get("features") or data))

    @app.post("/ai/recommend/skill-gap")
    def skill_gap():
        data = request.get_json(silent=True) or {}
        return jsonify(
            recommend_skill_gaps(
                candidate_skills=data.get("candidate_skills") or [],
                required_skills=data.get("required_skills") or [],
                job_skill_sets=data.get("job_skill_sets"),
            )
        )

    return app


if __name__ == "__main__":
    port = int(os.environ.get("AI_SERVICE_PORT", "5001"))
    create_ai_app().run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG", "0") == "1")
