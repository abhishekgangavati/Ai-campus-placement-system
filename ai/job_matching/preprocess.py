"""Text preprocessing helpers for TF-IDF similarity matching."""

from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "that", "this", "these", "those", "we", "our", "you", "your", "they", "their",
    "as", "it", "its", "into", "about", "across", "using", "such", "also",
}


def preprocess_text(text: str) -> str:
    """Lowercase, preserve technical tokens (C++, C#, .NET, Node.js), and drop basic stopwords."""
    if not text:
        return ""
    text = text.lower()
    text = text.replace("c++", "cplusplus ").replace("c#", "csharp ").replace("ci/cd", "cicd ")
    text = re.sub(r"[^a-z0-9.\-+#\s]", " ", text)
    tokens = [tok.strip(".-") for tok in text.split()]
    filtered = [tok for tok in tokens if tok and tok not in STOPWORDS and len(tok) > 1]
    return " ".join(filtered)
