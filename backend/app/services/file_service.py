"""Secure resume upload validation and private storage handler."""

from __future__ import annotations

import os
import uuid
import zipfile
from pathlib import Path
from typing import Tuple

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def _validate_magic_bytes(path: Path, ext: str) -> Tuple[bool, str]:
    """Verify file content matches its claimed extension (not blindly trusting filename)."""
    try:
        head = path.read_bytes()[:16]
    except OSError:
        return False, "Unable to read uploaded file."

    if len(head) == 0:
        return False, "Uploaded file is empty."

    if ext == "pdf":
        if not head.startswith(b"%PDF-"):
            return False, "File content does not match a valid PDF document."
        return True, ""

    if ext == "docx":
        if not zipfile.is_zipfile(path):
            return False, "File content does not match a valid DOCX document."
        try:
            with zipfile.ZipFile(path, "r") as zf:
                names = zf.namelist()
                if "[Content_Types].xml" not in names and not any(n.startswith("word/") for n in names):
                    return False, "Archive is missing DOCX document structure."
        except zipfile.BadZipFile:
            return False, "DOCX file appears corrupted."
        return True, ""

    if ext == "txt":
        # Reject obvious binary executable signatures
        if head.startswith((b"\x7fELF", b"MZ", b"%PDF", b"\x89PNG")):
            return False, "Binary file rejected; please upload a plain UTF-8 text resume."
        return True, ""

    return False, f"Unsupported file extension '.{ext}'."


def save_resume_upload(file_storage: FileStorage) -> dict:
    """Validate and save resume outside any public static folder using a UUID filename."""
    if not file_storage or not file_storage.filename:
        raise ValueError("Please choose a resume file to upload.")

    original_name = secure_filename(file_storage.filename) or "resume"
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    allowed = current_app.config["ALLOWED_RESUME_EXTENSIONS"]
    if ext not in allowed:
        raise ValueError(
            f"Unsupported file format '.{ext or 'unknown'}'. Allowed formats: {', '.join(sorted(allowed)).upper()}."
        )

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    secure_key = f"{uuid.uuid4().hex}.{ext}"
    dest = (upload_dir / secure_key).resolve()
    # Prevent path traversal
    if upload_dir.resolve() not in dest.parents:
        raise ValueError("Invalid storage destination.")

    file_storage.save(str(dest))
    size_bytes = os.path.getsize(dest)
    max_bytes = int(current_app.config["MAX_CONTENT_LENGTH"])
    if size_bytes > max_bytes:
        dest.unlink(missing_ok=True)
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    valid, err_msg = _validate_magic_bytes(dest, ext)
    if not valid:
        dest.unlink(missing_ok=True)
        raise ValueError(err_msg)

    return {
        "original_filename": original_name,
        "secure_file_key": secure_key,
        "file_type": ext,
        "file_size_bytes": size_bytes,
        "absolute_path": str(dest),
    }


def resolve_resume_path(secure_file_key: str) -> Path | None:
    """Safely resolve a stored resume key within the private upload directory."""
    if not secure_file_key or "/" in secure_file_key or "\\" in secure_file_key or ".." in secure_file_key:
        return None
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    candidate = (upload_dir / secure_file_key).resolve()
    if upload_dir not in candidate.parents or not candidate.is_file():
        return None
    return candidate
