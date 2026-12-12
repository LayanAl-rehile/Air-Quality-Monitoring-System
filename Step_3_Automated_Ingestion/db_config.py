"""Shared PostgreSQL connection settings for Step 3.

Environment variables:
  AIR_QUALITY_DB_HOST      default: 127.0.0.1
  AIR_QUALITY_DB_PORT      default: 5432
  AIR_QUALITY_DB_NAME      default: air_quality_final
  AIR_QUALITY_DB_USER      required (use the role shown by SELECT current_user)
  AIR_QUALITY_DB_PASSWORD  required
"""
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

def get_db_config():
    """Return psycopg connection kwargs, validating required settings."""
    user = os.getenv("AIR_QUALITY_DB_USER")
    if not user:
        raise RuntimeError(
            "AIR_QUALITY_DB_USER is not set. Use the PostgreSQL role returned by SELECT current_user."
        )

    password = os.getenv("AIR_QUALITY_DB_PASSWORD")
    if not password:
        raise RuntimeError(
            "AIR_QUALITY_DB_PASSWORD is not set. Set it before running Step 3."
        )

    try:
        port = int(os.getenv("AIR_QUALITY_DB_PORT", "5432"))
    except ValueError as exc:
        raise RuntimeError("AIR_QUALITY_DB_PORT must be an integer.") from exc

    return {
        "host": os.getenv("AIR_QUALITY_DB_HOST", "127.0.0.1"),
        "port": port,
        "dbname": os.getenv("AIR_QUALITY_DB_NAME", "air_quality_final"),
        "user": user,
        "password": password,
    }
