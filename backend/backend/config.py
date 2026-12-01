"""
App configuration.

DATABASE: SQLite for local dev (Phase 3). In Phase 4, swap SQLALCHEMY_DATABASE_URI
to a MySQL connection string (e.g. via an environment variable) -- no other
code changes needed since everything uses SQLAlchemy ORM.

  Example MySQL URI (Phase 4):
    "mysql+pymysql://username:password@localhost/solar_app"
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-in-production")

    # --- Database ---
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'app.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- File uploads ---
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    REPORTS_FOLDER = os.path.join(BASE_DIR, "reports")
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB max upload

    # --- ML model paths (point these at your Phase 1/2 .pkl and .h5 files) ---
    REGRESSOR_MODEL_PATH = os.environ.get("REGRESSOR_MODEL_PATH", "solar_regressor.pkl")
    CLASSIFIER_MODEL_PATH = os.environ.get("CLASSIFIER_MODEL_PATH", "solar_panel_classifier.pkl")
    SHADING_MODEL_PATH = os.environ.get("SHADING_MODEL_PATH", "shading_classifier.h5")
    SHADING_CLASS_NAMES_PATH = os.environ.get("SHADING_CLASS_NAMES_PATH", "shading_class_names.json")

    # --- External APIs ---
    NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
    GEOCODING_URL = "https://nominatim.openstreetmap.org/search"  # free, no API key needed
