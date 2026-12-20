"""Authentication, password hashing, and server-side session token service."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from app.database.db import get_db, utc_now_iso


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, password)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_session(user_id: int) -> tuple[str, str]:
    """Create a cryptographically random opaque session token stored hashed in SQLite."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    hours = int(current_app.config.get("SESSION_DURATION_HOURS", 24))
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=hours)).replace(microsecond=0).isoformat()
    db = get_db()
    db.execute(
        "INSERT INTO sessions (user_id, token_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (user_id, token_hash, expires_at, utc_now_iso()),
    )
    db.commit()
    return raw_token, expires_at


def revoke_session(raw_token: str) -> None:
    if not raw_token:
        return
    db = get_db()
    db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))
    db.commit()


def get_user_from_token(raw_token: str) -> dict | None:
    if not raw_token:
        return None
    db = get_db()
    row = db.execute(
        """
        SELECT u.id, u.name, u.email, u.role, u.status, u.created_at, s.expires_at
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = ?
        """,
        (_hash_token(raw_token),),
    ).fetchone()
    if not row:
        return None

    try:
        exp = datetime.fromisoformat(row["expires_at"])
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))
            db.commit()
            return None
    except ValueError:
        return None

    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
        "status": row["status"],
        "created_at": row["created_at"],
    }
