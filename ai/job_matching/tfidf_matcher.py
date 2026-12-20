"""TF-IDF vectorization and cosine similarity computation."""

from __future__ import annotations

import math
from collections import Counter

from ai.job_matching.preprocess import preprocess_text


def compute_tfidf_cosine_similarity(candidate_text: str, job_text: str) -> float:
    """Compute TF-IDF cosine similarity in [0.0, 1.0] between candidate and job text."""
    doc_a = preprocess_text(candidate_text)
    doc_b = preprocess_text(job_text)
    if not doc_a or not doc_b:
        return 0.0

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        matrix = vectorizer.fit_transform([doc_a, doc_b])
        score = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
        return max(0.0, min(1.0, round(score, 4)))
    except ImportError:
        # Lightweight pure-Python cosine fallback if scikit-learn is unavailable
        counts_a = Counter(doc_a.split())
        counts_b = Counter(doc_b.split())
        vocab = set(counts_a) | set(counts_b)
        dot = sum(counts_a[t] * counts_b[t] for t in vocab)
        norm_a = math.sqrt(sum(v * v for v in counts_a.values()))
        norm_b = math.sqrt(sum(v * v for v in counts_b.values()))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return max(0.0, min(1.0, round(dot / (norm_a * norm_b), 4)))
