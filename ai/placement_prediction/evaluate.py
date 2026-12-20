"""Model evaluation helpers: accuracy, precision, recall, F1, and confusion matrix."""

from __future__ import annotations

from typing import Any


def evaluate_predictions(y_true: list[int], y_pred: list[int]) -> dict[str, Any]:
    """Compute held-out classification metrics and confusion matrix."""
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "confusion_matrix": {
            "labels": ["not_placed", "placed"],
            "matrix": cm.tolist(),
        },
        "support": len(y_true),
    }
