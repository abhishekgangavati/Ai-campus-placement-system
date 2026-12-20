"""Notifications, faculty mentor views, and admin analytics/governance routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify

from app.database.db import get_db, utc_now_iso
from app.utils.security import login_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
@login_required
def list_notifications():
    db = get_db()
    rows = db.execute(
        """
        SELECT id, title, message, category, read_at, created_at
        FROM notifications
        WHERE recipient_user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT 50
        """,
        (g.current_user["id"],),
    ).fetchall()
    unread_count = sum(1 for r in rows if r["read_at"] is None)
    return jsonify({"notifications": [dict(r) for r in rows], "unread_count": unread_count})


@notifications_bp.patch("/<int:notif_id>/read")
@login_required
def mark_read(notif_id: int):
    db = get_db()
    db.execute(
        "UPDATE notifications SET read_at = ? WHERE id = ? AND recipient_user_id = ? AND read_at IS NULL",
        (utc_now_iso(), notif_id, g.current_user["id"]),
    )
    db.commit()
    return jsonify({"message": "Notification marked as read."})


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    db = get_db()
    db.execute(
        "UPDATE notifications SET read_at = ? WHERE recipient_user_id = ? AND read_at IS NULL",
        (utc_now_iso(), g.current_user["id"]),
    )
    db.commit()
    return jsonify({"message": "All notifications marked as read."})
