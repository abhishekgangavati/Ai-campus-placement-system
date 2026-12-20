"""Hybrid job-skill similarity combining TF-IDF cosine score with structured skill overlap."""

from __future__ import annotations

from typing import Any, Iterable

from ai.job_matching.tfidf_matcher import compute_tfidf_cosine_similarity
from ai.resume_parser.skill_extractor import extract_skills, normalize_skill_name

MATCHER_VERSION = "tfidf-overlap-matcher-v1.2"
RESPONSIBLE_AI_NOTE = (
    "This is a text-and-skill similarity estimate to support human review. "
    "It is NOT a hiring probability, ranking mandate, or automated selection decision."
)


def match_candidate_to_job(
    candidate_skills: Iterable[str] | None,
    resume_text: str | None,
    job_required_skills: Iterable[str] | None,
    job_description: str | None,
    job_title: str = "",
) -> dict[str, Any]:
    """Compare candidate profile/resume against job requirements and explain the result."""
    norm_candidate = {
        normalize_skill_name(s) for s in (candidate_skills or []) if normalize_skill_name(s)
    }
    if resume_text:
        extracted = extract_skills(resume_text)
        norm_candidate.update(extracted["skills"])

    norm_required_list: list[str] = []
    seen_req: set[str] = set()
    for skill in job_required_skills or []:
        canonical = normalize_skill_name(skill)
        if canonical and canonical.lower() not in seen_req:
            seen_req.add(canonical.lower())
            norm_required_list.append(canonical)

    candidate_lookup = {s.lower(): s for s in norm_candidate}
    matched_skills = [s for s in norm_required_list if s.lower() in candidate_lookup]
    missing_skills = [s for s in norm_required_list if s.lower() not in candidate_lookup]
    extra_skills = sorted(
        [s for s in norm_candidate if s.lower() not in seen_req]
    )

    skill_overlap = (
        round(len(matched_skills) / len(norm_required_list), 4)
        if norm_required_list
        else 0.0
    )

    candidate_corpus = " ".join(
        filter(None, [resume_text or "", " ".join(sorted(norm_candidate))])
    )
    job_corpus = " ".join(
        filter(None, [job_title, job_description or "", " ".join(norm_required_list)])
    )
    text_similarity = compute_tfidf_cosine_similarity(candidate_corpus, job_corpus)

    # Transparent weighted blend: 65% structured required-skill overlap + 35% TF-IDF text similarity
    if norm_required_list:
        combined_score = round((0.65 * skill_overlap) + (0.35 * text_similarity), 4)
        formula = "0.65 * structured_skill_overlap + 0.35 * tfidf_cosine_similarity"
    else:
        combined_score = text_similarity
        formula = "1.00 * tfidf_cosine_similarity (no structured required skills provided)"

    score_pct = round(combined_score * 100, 1)
    if score_pct >= 75:
        band = "Strong Skill Alignment"
    elif score_pct >= 50:
        band = "Moderate Skill Alignment"
    elif score_pct >= 25:
        band = "Developing Alignment"
    else:
        band = "Low Initial Alignment"

    return {
        "similarity_score": score_pct,
        "similarity_ratio": combined_score,
        "score_label": "Similarity Measure (not hiring probability)",
        "alignment_band": band,
        "components": {
            "structured_skill_overlap": round(skill_overlap * 100, 1),
            "tfidf_cosine_similarity": round(text_similarity * 100, 1),
            "formula": formula,
        },
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "additional_candidate_skills": extra_skills[:12],
        "explanation": (
            f"Matched {len(matched_skills)} of {len(norm_required_list)} listed required skills "
            f"({round(skill_overlap * 100, 1)}% overlap) with {round(text_similarity * 100, 1)}% "
            "TF-IDF textual similarity between profile/resume text and job description."
            if norm_required_list
            else f"Computed {round(text_similarity * 100, 1)}% TF-IDF textual similarity against job description."
        ),
        "limitations": RESPONSIBLE_AI_NOTE,
        "model_version": MATCHER_VERSION,
    }
