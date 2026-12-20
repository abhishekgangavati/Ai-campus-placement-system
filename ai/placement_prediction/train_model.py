"""Train and compare placement-readiness classifiers on a consented, labelled CSV dataset.

IMPORTANT (Responsible AI):
This script MUST only be run with real, consented, representative institutional data.
Never fabricate placement labels for deployment decisions.

Expected CSV columns:
  cgpa, backlog_count, skill_count, project_count, internship_count, certification_count, placed (0/1)
"""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai.placement_prediction.evaluate import evaluate_predictions

FEATURE_COLUMNS = [
    "cgpa",
    "backlog_count",
    "skill_count",
    "project_count",
    "internship_count",
    "certification_count",
]
TARGET_COLUMN = "placed"
MODEL_DIR = Path(__file__).resolve().parent.parent / "models"


def train_and_compare(csv_path: str | Path, output_dir: str | Path | None = None) -> dict[str, Any]:
    """Train Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting."""
    import pandas as pd
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    df = pd.read_csv(csv_path)
    missing = [col for col in FEATURE_COLUMNS + [TARGET_COLUMN] if col not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    if len(df) < 40:
        raise ValueError(
            "Dataset has fewer than 40 rows. Collect sufficient representative labelled data before training."
        )

    X = df[FEATURE_COLUMNS].fillna(0)
    y = df[TARGET_COLUMN].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y if y.nunique() > 1 else None
    )

    candidates = {
        "logistic_regression": Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]
        ),
        "decision_tree": DecisionTreeClassifier(max_depth=5, random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=120, max_depth=7, random_state=42),
        "gradient_boosting": GradientBoostingClassifier(random_state=42),
    }

    results: dict[str, Any] = {}
    best_name = ""
    best_f1 = -1.0
    best_model = None

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test).tolist()
        metrics = evaluate_predictions(y_test.tolist(), preds)
        results[name] = metrics
        if metrics["f1_score"] > best_f1:
            best_f1 = metrics["f1_score"]
            best_name = name
            best_model = model

    out_dir = Path(output_dir) if output_dir else MODEL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    version = f"readiness-{best_name}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    artifact_path = out_dir / "readiness_model.pkl"
    report_path = out_dir / "readiness_evaluation.json"

    report = {
        "model_version": version,
        "selected_model": best_name,
        "feature_columns": FEATURE_COLUMNS,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "comparison": results,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "limitations": (
            "Model reflects historical institutional patterns only. Do not use predictions "
            "as the sole basis for shortlisting, advising, or rejecting candidates."
        ),
    }

    with artifact_path.open("wb") as handle:
        pickle.dump({"model": best_model, "report": report}, handle)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train placement-readiness model from consented CSV.")
    parser.add_argument("--data", required=True, help="Path to labelled institutional CSV dataset.")
    parser.add_argument("--out", default=None, help="Output directory for model artifact and report.")
    args = parser.parse_args()
    report = train_and_compare(args.data, args.out)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
