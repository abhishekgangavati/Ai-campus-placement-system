"""Resume text extraction with format validation and OCR-required detection."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PARSER_VERSION = "resume-parser-v1.2"


def clean_extracted_text(raw_text: str) -> str:
    """Normalize whitespace, line endings, and common bullet artifacts."""
    if not raw_text:
        return ""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", " ").replace("\u00a0", " ")
    # Normalize bullet symbols into readable dashes
    text = re.sub(r"[•▪◦‣●■]", "- ", text)
    # Collapse excessive horizontal whitespace while preserving paragraph breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_from_pdf(file_path: Path) -> tuple[str, list[str], dict[str, Any]]:
    warnings: list[str] = []
    meta: dict[str, Any] = {"pages": 0}
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "PDF extraction dependency 'pypdf' is not installed. Run: pip install pypdf"
        ) from exc

    reader = PdfReader(str(file_path))
    if reader.is_encrypted:
        warnings.append("PDF appears to be password-protected; text could not be extracted.")
        return "", warnings, meta

    meta["pages"] = len(reader.pages)
    chunks: list[str] = []
    for page in reader.pages:
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        if page_text.strip():
            chunks.append(page_text)

    combined = "\n\n".join(chunks)
    if len(combined.strip()) < 40:
        warnings.append(
            "Very little selectable text was detected. This PDF may be scanned/image-only and require OCR or manual profile entry."
        )
    return combined, warnings, meta


def _extract_from_docx(file_path: Path) -> tuple[str, list[str], dict[str, Any]]:
    warnings: list[str] = []
    meta: dict[str, Any] = {"paragraphs": 0, "tables": 0}
    try:
        import docx
    except ImportError as exc:
        raise RuntimeError(
            "DOCX extraction dependency 'python-docx' is not installed. Run: pip install python-docx"
        ) from exc

    document = docx.Document(str(file_path))
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
    meta["paragraphs"] = len(paragraphs)

    table_lines: list[str] = []
    meta["tables"] = len(document.tables)
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
            if cells:
                table_lines.append(" | ".join(cells))

    combined = "\n".join(paragraphs + table_lines)
    if not combined.strip():
        warnings.append("No readable text found in DOCX file. Please add your skills manually.")
    return combined, warnings, meta


def _extract_from_txt(file_path: Path) -> tuple[str, list[str], dict[str, Any]]:
    warnings: list[str] = []
    raw_bytes = file_path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1", errors="replace")
        warnings.append("Text encoding fallback (latin-1) was used while reading this file.")
    return text, warnings, {"bytes": len(raw_bytes)}


def extract_basic_sections(text: str) -> dict[str, list[str]]:
    """Lightweight heuristic extraction for reviewable hints (email, phone, education/project markers)."""
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)))
    phones = sorted(set(re.findall(r"(?:\+91[\s-]?)?[6-9]\d{9}\b", text)))
    cgpa_matches = re.findall(r"(?:cgpa|gpa)\s*[:=-]?\s*(\d(?:\.\d{1,2})?)", text, flags=re.IGNORECASE)
    headings = [
        h
        for h in ("education", "skills", "projects", "internships", "experience", "certifications", "achievements")
        if re.search(rf"\b{h}\b", text, flags=re.IGNORECASE)
    ]
    return {
        "emails": emails[:3],
        "phones": phones[:3],
        "cgpa_hints": cgpa_matches[:2],
        "detected_sections": headings,
    }


def parse_resume_file(file_path: str | os.PathLike[str], original_ext: str | None = None) -> dict[str, Any]:
    """Parse an authorized resume file (PDF, DOCX, or TXT) into structured text and diagnostics."""
    path = Path(file_path)
    timestamp = datetime.now(timezone.utc).isoformat()
    if not path.exists() or not path.is_file():
        return {
            "status": "failed",
            "extracted_text": "",
            "char_count": 0,
            "word_count": 0,
            "warnings": ["Resume file could not be located on the server."],
            "sections": {},
            "metadata": {},
            "parser_version": PARSER_VERSION,
            "processed_at": timestamp,
        }

    ext = (original_ext or path.suffix).lower().lstrip(".")
    warnings: list[str] = []
    meta: dict[str, Any] = {"file_type": ext}
    try:
        if ext == "pdf":
            raw_text, w, m = _extract_from_pdf(path)
        elif ext == "docx":
            raw_text, w, m = _extract_from_docx(path)
        elif ext == "txt":
            raw_text, w, m = _extract_from_txt(path)
        else:
            return {
                "status": "unsupported",
                "extracted_text": "",
                "char_count": 0,
                "word_count": 0,
                "warnings": [f"File type '.{ext}' is not supported. Supported formats: PDF, DOCX, TXT."],
                "sections": {},
                "metadata": meta,
                "parser_version": PARSER_VERSION,
                "processed_at": timestamp,
            }
        warnings.extend(w)
        meta.update(m)
    except Exception as exc:
        return {
            "status": "failed",
            "extracted_text": "",
            "char_count": 0,
            "word_count": 0,
            "warnings": [f"Resume parsing error: {exc}"],
            "sections": {},
            "metadata": meta,
            "parser_version": PARSER_VERSION,
            "processed_at": timestamp,
        }

    cleaned = clean_extracted_text(raw_text)
    word_count = len(cleaned.split()) if cleaned else 0
    if not cleaned:
        status = "ocr_required" if ext == "pdf" else "empty"
    elif ext == "pdf" and len(cleaned) < 40:
        status = "ocr_required"
    else:
        status = "parsed"

    return {
        "status": status,
        "extracted_text": cleaned,
        "char_count": len(cleaned),
        "word_count": word_count,
        "warnings": warnings,
        "sections": extract_basic_sections(cleaned) if cleaned else {},
        "metadata": meta,
        "parser_version": PARSER_VERSION,
        "processed_at": timestamp,
    }
