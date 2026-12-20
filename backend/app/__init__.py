"""Flask application factory for the AI-Based Campus Placement Management System."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from app.config import CONFIG_MAP
from app.database.db import close_db, init_db
from app.database.seed import seed_database
from app.routes.admin import admin_bp
from app.routes.ai import ai_bp
from app.routes.applications import applications_bp
from app.routes.auth import auth_bp
from app.routes.companies import companies_bp
from app.routes.jobs import jobs_bp
from app.routes.mentor import mentor_bp
from app.routes.notifications import notifications_bp
from app.routes.students import students_bp
from app.utils.errors import register_error_handlers


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    env = config_name or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__, static_folder=None)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))
    if config_overrides:
        app.config.update(config_overrides)

    # Ensure private resume folder exists
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Enable CORS for decoupled frontend dev deployments
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}}, supports_credentials=True)

    # Initialize database & optional demo seed
    init_db(app)
    if app.config.get("SEED_DEMO_DATA"):
        seed_database(app.config["DATABASE_PATH"])

    app.teardown_appcontext(close_db)
    register_error_handlers(app)

    # Security response headers
    @app.after_request
    def _security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Register API blueprints
    for bp in (
        auth_bp,
        students_bp,
        companies_bp,
        jobs_bp,
        applications_bp,
        ai_bp,
        notifications_bp,
        mentor_bp,
        admin_bp,
    ):
        app.register_blueprint(bp)

    @app.get("/api/health")
    def api_health():
        return jsonify({"status": "ok", "service": "campus-placement-backend"})

    # Serve frontend pages and static assets cleanly from ../frontend
    frontend_root = Path(app.config["FRONTEND_DIR"]).resolve()
    pages_dir = frontend_root / "src" / "pages"

    PAGE_ROUTES = {
        "/": "landing.html",
        "/landing": "landing.html",
        "/login": "login.html",
        "/register": "register.html",
        "/student": "student.html",
        "/recruiter": "recruiter.html",
        "/mentor": "mentor.html",
        "/admin": "admin.html",
    }

    for idx, (route_path, filename) in enumerate(PAGE_ROUTES.items()):
        def _make_handler(fname: str):
            def _handler():
                return send_from_directory(str(pages_dir), fname)
            return _handler
        slug = route_path.strip("/") or "home"
        app.add_url_rule(route_path, endpoint=f"page_{slug}_{idx}", view_func=_make_handler(filename))

    @app.get("/favicon.ico")
    def favicon():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<rect width="32" height="32" rx="8" fill="#123B36"/>'
            '<path d="M16 7L6 12l10 5 10-5-10-5zm-10 9l10 5 10-5m-10 4l10 5 10-5" '
            'fill="none" stroke="#A9CDB8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            '</svg>'
        )
        return svg, 200, {"Content-Type": "image/svg+xml"}

    @app.get("/assets/<path:filename>")
    def serve_assets(filename: str):
        return send_from_directory(str(frontend_root / "src" / "assets"), filename)

    @app.get("/css/<path:filename>")
    def serve_css(filename: str):
        return send_from_directory(str(frontend_root / "src" / "css"), filename)

    @app.get("/js/<path:filename>")
    def serve_js(filename: str):
        return send_from_directory(str(frontend_root / "src" / "js"), filename)

    @app.get("/public/<path:filename>")
    def serve_public(filename: str):
        return send_from_directory(str(frontend_root / "public"), filename)

    return app
