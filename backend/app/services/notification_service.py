"""Privacy-safe in-app notification service."""

from __future__ import annotations

from app.database.db import get_db, utc_now_iso


def notify_user(
    recipient_user_id: int,
    title: str,
    message: str,
    category: str = "info",
    commit: bool = False,
) -> None:
    db = get_db()
    db.execute(
        """
        INSERT INTO notifications (recipient_user_id, title, message, category, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (recipient_user_id, title[:120], message[:500], category[:40], utc_now_iso()),
    )
    if commit:
        db.commit()
