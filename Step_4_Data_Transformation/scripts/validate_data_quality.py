import sys
import json
from pathlib import Path
from datetime import datetime

import psycopg


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]
STEP3_DIR = PROJECT_ROOT / "Step_3_Automated_Ingestion"
REPORTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "reports"

sys.path.insert(0, str(STEP3_DIR))

from db_config import get_db_config


def run_quality_checks(cursor):

    checks = {
        "Total observations": """
            SELECT COUNT(*) FROM observations
        """,

        "Total measurements": """
            SELECT COUNT(*) FROM measurements
        """,

        "Measurements with missing values": """
            SELECT COUNT(*)
            FROM measurements
            WHERE measurement_value IS NULL
        """,

        "Observations without location": """
            SELECT COUNT(*)
            FROM observations
            WHERE location_id IS NULL
        """,

        "Locations with invalid latitude": """
            SELECT COUNT(*)
            FROM locations
            WHERE latitude < -90 OR latitude > 90
        """,

        "Locations with invalid longitude": """
            SELECT COUNT(*)
            FROM locations
            WHERE longitude < -180 OR longitude > 180
        """,

        "Observations with negative sampling rate": """
            SELECT COUNT(*)
            FROM observations
            WHERE sampling_rate < 0
        """,

        "Duplicate observations": """
            SELECT COUNT(*)
            FROM (
                SELECT external_record_id, source_id
                FROM observations
                GROUP BY external_record_id, source_id
                HAVING COUNT(*) > 1
            ) AS duplicates
        """,

        "Duplicate measurements": """
            SELECT COUNT(*)
            FROM (
                SELECT observation_id, measurement_type
                FROM measurements
                GROUP BY observation_id, measurement_type
                HAVING COUNT(*) > 1
            ) AS duplicates
        """,

        "Sensors without sensor type": """
            SELECT COUNT(*)
            FROM sensors
            WHERE sensor_type IS NULL
        """,
    }

    results = {}

    for check_name, query in checks.items():
        cursor.execute(query)
        results[check_name] = cursor.fetchone()[0]

    return results


def main():

    print("STEP 4 - Data Quality Validation")
    print("=" * 50)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    db_config = get_db_config()

    with psycopg.connect(**db_config) as connection:
        with connection.cursor() as cursor:
            results = run_quality_checks(cursor)

    print("\nDATA QUALITY RESULTS")
    print("=" * 50)

    for check_name, count in results.items():
        status = "PASS" if count == 0 else "REVIEW"
        print(f"{check_name}: {count} [{status}]")

    report = {
        "generated_at": datetime.now().isoformat(),
        "validation_results": results,
        "note": (
            "REVIEW indicates records requiring attention. "
            "It does not automatically mean the data is incorrect."
        )
    }

    report_file = REPORTS_DIR / "data_quality_report.json"

    with open(report_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print("\nReport saved to:")
    print(report_file)

    print("\nData quality validation completed.")


if __name__ == "__main__":
    main()