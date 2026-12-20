"""Environment-based Flask configuration for development, testing, and production."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
PROJECT_ROOT = BASE_DIR.parent  # campus-placement-management/


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DATABASE_PATH = os.environ.get("DATABASE_PATH") or str(BASE_DIR / "campus_placement.db")
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER") or str(BASE_DIR / "uploads" / "resumes")
    FRONTEND_DIR = str(PROJECT_ROOT / "frontend")
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))  # 5 MB
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx", "txt"}
    SESSION_DURATION_HOURS = int(os.environ.get("SESSION_DURATION_HOURS", "24"))
    AI_SERVICE_URL = os.environ.get("AI_SERVICE_URL", "").strip()
    AUTO_APPROVE_COMPANIES = os.environ.get("AUTO_APPROVE_COMPANIES", "0") == "1"
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000").split(",")
        if origin.strip()
    ]
    SEED_DEMO_DATA = os.environ.get("SEED_DEMO_DATA", "1") == "1"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SEED_DEMO_DATA = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    SEED_DEMO_DATA = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
