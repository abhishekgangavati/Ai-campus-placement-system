"""Conditional placement-readiness estimator.

Per PRD Section 10.3 & 21:
- Only serves ML model predictions if a validated, institution-supplied model artifact exists.
- Otherwise returns a transparent, auditable Readiness Checklist instead of inventing ML labels.
"""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

CHECKLIST_VERSION = "readiness-checklist-v1.2"
MODEL_ARTIFACT_PATH = Path(__file__).resolve().parent.parent / "models" / "readiness_model.pkl"


def _evaluate_transparent_checklist(features: dict[str, Any]) -> dict[str, Any]:
    cgpa = float(features.get("cgpa") or 0)
    backlogs = int(features.get("backlog_count") or 0)
    skill_count = int(features.get("skill_count") or 0)
    project_count = int(features.get("project_count") or 0)
    internship_count = int(features.get("internship_count") or 0)
    cert_count = int(features.get("certification_count") or 0)
    has_resume = bool(features.get("has_resume", False))

    checks = [
        {
            "criterion": "Academic standing (CGPA >= 7.0)",
            "met": cgpa >= 7.0,
            "current": f"{cgpa:.2f}",
            "tip": "Maintain steady semester scores to clear most drive cutoffs.",
            "weight": 20,
        },
        {
            "criterion": "Zero active backlogs",
            "met": backlogs == 0,
            "current": str(backlogs),
            "tip": "Prioritize clearing active backlogs before peak recruitment season.",
            "weight": 15,
        },
        {
            "criterion": "Core skill coverage (at least 5 documented skills)",
            "met": skill_count >= 5,
            "current": f"{skill_count} skills",
            "tip": "Add verified technical and problem-solving skills to your profile.",
            "weight": 20,
        },
        {
            "criterion": "Applied projects (at least 2 projects)",
            "met": project_count >= 2,
            "current": f"{project_count} projects",
            "tip": "Document problem statement, stack, and measurable outcomes for each project.",
            "weight": 15,
        },
        {
            "criterion": "Practical exposure (at least 1 internship)",
            "met": internship_count >= 1,
            "current": f"{internship_count} internship(s)",
            "tip": "Pursue summer internships, open-source contributions, or capstone industry projects.",
            "weight": 10,
        },
        {
            "criterion": "Certifications (at least 1 relevant certification)",
            "met": cert_count >= 1,
            "current": f"{cert_count} certification(s)",
            "tip": "Complete a recognized cloud, SQL, Python, or domain certification.",
            "weight": 10,
        },
        {
            "criterion": "Resume uploaded and analyzed",
            "met": has_resume,
            "current": "Uploaded" if has_resume else "Pending",
            "tip": "Upload your latest PDF/DOCX resume so skill matching works accurately.",
            "weight": 10,
        },
    ]

    earned = sum(c["weight"] for c in checks if c["met"])
    if earned >= 80:
        category = "Well Prepared"
    elif earned >= 55:
        category = "On Track"
    else:
        category = "Building Foundations"

    next_actions = [c["tip"] for c in checks if not c["met"]][:3]

    return {
        "mode": "transparent_checklist",
        "readiness_score": earned,
        "readiness_category": category,
        "score_label": "Checklist Readiness Indicator (not an ML probability)",
        "checks": checks,
        "next_actions": next_actions,
        "model_available": False,
        "model_version": CHECKLIST_VERSION,
        "limitations": (
            "No consented, labelled institutional placement dataset has been loaded for ML training. "
            "Showing a transparent, rule-based preparation checklist instead of fabricated model predictions."
        ),
    }


def predict_readiness(features: dict[str, Any], artifact_path: Path | None = None) -> dict[str, Any]:
    """Return validated ML readiness estimate if model exists; otherwise transparent checklist."""
    path = artifact_path or MODEL_ARTIFACT_PATH
    if not path.exists():
        return _evaluate_transparent_checklist(features)

    try:
        with path.open("rb") as handle:
            bundle = pickle.load(handle)
        model = bundle["model"]
        report = bundle["report"]
        cols = report["feature_columns"]
        row = [[float(features.get(c) or 0) for c in cols]]
        if hasattr(model, "predict_proba"):
            prob = float(model.predict_proba(row)[0][1])
        else:
            prob = float(model.predict(row)[0])
        pct = round(prob * 100, 1)
        category = "High Readiness" if pct >= 70 else ("Moderate Readiness" if pct >= 45 else "Needs Preparation")
        checklist = _evaluate_transparent_checklist(features)
        return {
            "mode": "validated_ml_model",
            "readiness_score": pct,
            "readiness_category": category,
            "score_label": "Validated Model Estimate (decision-support only)",
            "checks": checklist["checks"],
            "next_actions": checklist["next_actions"],
            "model_available": True,
            "model_version": report.get("model_version", "unknown"),
            "evaluation_summary": report.get("comparison", {}).get(report.get("selected_model", ""), {}),
            "limitations": report.get(
                "limitations",
                "Decision-support estimate only; never guarantees placement outcomes.",
            ),
        }
    except Exception as exc:
        fallback = _evaluate_transparent_checklist(features)
        fallback["warnings"] = [f"ML model artifact could not be loaded ({exc}); fell back to checklist."]
        return fallback
