"""Consistent JSON API error responses with request IDs."""

from __future__ import annotations

import uuid
from typing import Any

from flask import Flask, g, jsonify


def api_error(
    code: str,
    message: str,
    status_code: int = 400,
    field_errors: dict[str, str] | None = None,
):
    payload: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "field_errors": field_errors or {},
            "request_id": getattr(g, "request_id", str(uuid.uuid4())[:8]),
        }
    }
    return jsonify(payload), status_code


def register_error_handlers(app: Flask) -> None:
    @app.before_request
    def _assign_request_id():
        g.request_id = str(uuid.uuid4())[:12]

    @app.errorhandler(400)
    def handle_400(err):
        return api_error("BAD_REQUEST", str(getattr(err, "description", "Bad request.")), 400)

    @app.errorhandler(401)
    def handle_401(_err):
        return api_error("UNAUTHORIZED", "Authentication required.", 401)

    @app.errorhandler(403)
    def handle_403(_err):
        return api_error("FORBIDDEN", "You do not have permission to perform this action.", 403)

    @app.errorhandler(404)
    def handle_404(_err):
        return api_error("NOT_FOUND", "The requested resource was not found.", 404)

    @app.errorhandler(413)
    def handle_413(_err):
        return api_error("FILE_TOO_LARGE", "Uploaded file exceeds the maximum allowed size (5 MB).", 413)

    @app.errorhandler(500)
    def handle_500(_err):
        return api_error("INTERNAL_ERROR", "An unexpected server error occurred.", 500)
