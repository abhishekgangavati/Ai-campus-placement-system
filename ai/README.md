# AI / ML Decision-Support Service

This folder contains independently testable NLP and ML components for the **AI-Based Campus Placement Management System**.

## Modules
- `resume_parser/`: PDF/DOCX/TXT text extraction with OCR-required detection (`extract_text.py`) and controlled-vocabulary skill extraction (`skill_extractor.py`).
- `job_matching/`: Text preprocessing (`preprocess.py`), TF-IDF cosine similarity (`tfidf_matcher.py`), and hybrid similarity + required-skill overlap (`similarity.py`).
- `placement_prediction/`: Conditional readiness estimation (`predict.py` falls back to a transparent checklist when no consented labelled model exists), training pipeline (`train_model.py`), and metrics (`evaluate.py`).
- `recommendations/`: Prioritized skill-gap recommendations (`skill_gap.py`).
- `service.py`: Optional standalone Flask service exposing `/ai/resume/parse`, `/ai/resume/skills`, `/ai/match/job`, `/ai/predict/readiness`, and `/ai/recommend/skill-gap`.

## Running Standalone (Optional)
```bash
pip install -r requirements-ai.txt
python service.py
```
By default, the backend calls these Python modules cleanly in-process so single-command startup works out of the box. Set `AI_SERVICE_URL=http://127.0.0.1:5001` in `.env` to run `ai/` as a separate HTTP service.

## Responsible AI Notice
- Similarity scores are **not** hiring probabilities.
- Do **not** commit real student resumes or private institutional datasets to `datasets/`.
- Placement readiness ML training requires consented, representative, properly labelled data.
