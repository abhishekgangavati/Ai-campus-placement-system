"""Authentication and role-based access control decorators."""

from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import g, request

from app.services.auth_service import get_user_from_token
from app.utils.errors import api_error


def _extract_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get("cpm_session")
    if cookie_token:
        return cookie_token.strip()
    return None


def get_optional_current_user() -> dict | None:
    token = _extract_token()
    if not token:
        return None
    user = get_user_from_token(token)
    if user:
        g.current_user = user
        g.current_token = token
    return user


def login_required(fn: Callable):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_optional_current_user()
        if not user:
            return api_error("UNAUTHORIZED", "Please sign in to access this resource.", 401)
        if user["status"] != "active":
            return api_error("ACCOUNT_INACTIVE", "Your account is not active. Contact the placement office.", 403)
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles: str):
    def decorator(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_optional_current_user()
            if not user:
                return api_error("UNAUTHORIZED", "Please sign in to access this resource.", 401)
            if user["status"] != "active":
                return api_error("ACCOUNT_INACTIVE", "Your account is not active.", 403)
            if user["role"] not in allowed_roles:
                return api_error(
                    "FORBIDDEN",
                    "You do not have permission for this action.",
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
