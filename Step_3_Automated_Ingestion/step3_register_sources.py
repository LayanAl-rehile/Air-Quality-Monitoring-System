# STEP 3 - Register Data Sources
# Purpose: Register API sources in PostgreSQL.
# This script does not modify the Step 2 database schema.

import sys

import psycopg

from db_config import get_db_config


SOURCES = [
    ("Sensor.Community V1", "v1"),
    ("Sensor.Community V2", "v2"),
    ("Open-Meteo Weather", "v1"),
]


def register_sources():

    print("STEP 3 - Register Data Sources")
    print("=" * 45)


    try:
        with psycopg.connect(
            **get_db_config(),
            connect_timeout=5
        ) as connection:

            with connection.cursor() as cursor:

                for source_name, api_version in SOURCES:

                    cursor.execute(
                        """
                        INSERT INTO data_sources
                            (source_name, api_version)
                        VALUES (%s, %s)
                        ON CONFLICT (source_name) DO NOTHING;
                        """,
                        (source_name, api_version)
                    )

                cursor.execute(
                    """
                    SELECT source_id, source_name, api_version
                    FROM data_sources
                    ORDER BY source_id;
                    """
                )

                records = cursor.fetchall()

                print("\nRegistered data sources:")

                for source_id, source_name, version in records:

                    print(
                        f"ID: {source_id} | "
                        f"Source: {source_name} | "
                        f"Version: {version}"
                    )

        print("\nSTEP 3 - Source registration successful.")

    except psycopg.Error as error:

        print(f"Database error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    register_sources()
    