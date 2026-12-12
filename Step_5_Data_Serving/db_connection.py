
import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def get_connection():
    """Create a connection to the project PostgreSQL database."""

    return psycopg.connect(
        host=os.getenv("AIR_QUALITY_DB_HOST", "127.0.0.1"),
        port=os.getenv("AIR_QUALITY_DB_PORT", "5432"),
        dbname=os.getenv("AIR_QUALITY_DB_NAME", "air_quality_final"),
        user=os.getenv("AIR_QUALITY_DB_USER", "postgres"),
        password=os.getenv("AIR_QUALITY_DB_PASSWORD"),
        connect_timeout=10
    )


def test_connection():
    """Test the database connection."""

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user;")
            return cursor.fetchone()
