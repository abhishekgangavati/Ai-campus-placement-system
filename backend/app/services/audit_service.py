"""Audit trail logging for security-relevant and shortlist decisions."""

from __future__ import annotations

import json
from typing import Any

from app.database.db import get_db, utc_now_iso


def log_audit_event(
    actor_user_id: int | None,
    action: str,
    target_type: str,
    target_id: str | int | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> None:
    db = get_db()
    db.execute(
        """
        INSERT INTO audit_events (actor_user_id, action, target_type, target_id, details_json, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            actor_user_id,
            action,
            target_type,
            str(target_id) if target_id is not None else None,
            json.dumps(details or {}),
            utc_now_iso(),
        ),
    )
    if commit:
        db.commit()
