
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import psycopg
except ImportError:
    psycopg = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
STEP3_DIR = PROJECT_ROOT / "Step_3_Automated_Ingestion"
REPORTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "reports"

sys.path.insert(0, str(STEP3_DIR))
from db_config import get_db_config


INFORMATIONAL_CHECKS = {
    "Total observations",
    "Total measurements",
    "Total sensors",
    "Total locations",
    "German observations with missing sampling rate",
}


def run_quality_checks(cursor):

    checks = {

        # Informational counts - Germany only

        "Total observations": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
        """,

        "Total measurements": """
            SELECT COUNT(*)
            FROM measurements m
            JOIN observations o ON o.observation_id = m.observation_id
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
        """,

        "Total sensors": """
            SELECT COUNT(DISTINCT s.sensor_id)
            FROM sensors s
            JOIN observations o ON o.sensor_id = s.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
        """,

        "Total locations": """
            SELECT COUNT(*)
            FROM locations
            WHERE country_code = 'DE'
        """,

        # Germany-specific quality checks

        "Measurements with missing or non-finite values": """
            SELECT COUNT(*)
            FROM measurements m
            JOIN observations o ON o.observation_id = m.observation_id
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND (
                  m.measurement_value IS NULL
                  OR m.measurement_value::text IN
                     ('NaN', 'Infinity', '-Infinity')
              )
        """,

        "PM measurements outside review range (<0 or >1000)": """
            SELECT COUNT(*)
            FROM measurements m
            JOIN observations o ON o.observation_id = m.observation_id
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND m.measurement_type IN ('P1', 'P2')
              AND m.measurement_value IS NOT NULL
              AND m.measurement_value::text NOT IN
                  ('NaN', 'Infinity', '-Infinity')
              AND (
                  m.measurement_value < 0
                  OR m.measurement_value > 1000
              )
        """,

        "German observations missing their own location": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l ON l.location_id = s.location_id
            WHERE o.location_id IS NULL
              AND l.country_code = 'DE'
        """,

        "Locations with invalid latitude": """
            SELECT COUNT(*)
            FROM locations
            WHERE country_code = 'DE'
              AND (latitude < -90 OR latitude > 90)
        """,

        "Locations with invalid longitude": """
            SELECT COUNT(*)
            FROM locations
            WHERE country_code = 'DE'
              AND (longitude < -180 OR longitude > 180)
        """,

        "Placeholder (0,0) locations": """
            SELECT COUNT(*)
            FROM locations
            WHERE country_code = 'DE'
              AND latitude = 0
              AND longitude = 0
        """,

        "Observations with negative sampling rate": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND o.sampling_rate < 0
        """,

        "German observations with missing sampling rate": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND o.sampling_rate IS NULL
        """,

        "Duplicate observations": """
            SELECT COUNT(*)
            FROM (
                SELECT o.external_record_id, o.source_id
                FROM observations o
                JOIN sensors s ON s.sensor_id = o.sensor_id
                JOIN locations l
                  ON l.location_id = COALESCE(o.location_id, s.location_id)
                WHERE l.country_code = 'DE'
                GROUP BY o.external_record_id, o.source_id
                HAVING COUNT(*) > 1
            ) AS duplicates
        """,

        "Duplicate measurements": """
            SELECT COUNT(*)
            FROM (
                SELECT m.observation_id, m.measurement_type
                FROM measurements m
                JOIN observations o ON o.observation_id = m.observation_id
                JOIN sensors s ON s.sensor_id = o.sensor_id
                JOIN locations l
                  ON l.location_id = COALESCE(o.location_id, s.location_id)
                WHERE l.country_code = 'DE'
                GROUP BY m.observation_id, m.measurement_type
                HAVING COUNT(*) > 1
            ) AS duplicates
        """,

        "Sensors without sensor type": """
            SELECT COUNT(DISTINCT s.sensor_id)
            FROM sensors s
            JOIN observations o ON o.sensor_id = s.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND s.sensor_type IS NULL
        """,

        "Observations whose sensor source differs": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            JOIN locations l
              ON l.location_id = COALESCE(o.location_id, s.location_id)
            WHERE l.country_code = 'DE'
              AND o.source_id IS DISTINCT FROM s.source_id
        """,

        # Global checks - all countries

        "Observations with no resolvable location (country unknown)": """
            SELECT COUNT(*)
            FROM observations o
            JOIN sensors s ON s.sensor_id = o.sensor_id
            WHERE o.location_id IS NULL
              AND s.location_id IS NULL
        """,

        "Locations with unknown country": """
            SELECT COUNT(*)
            FROM locations
            WHERE country_code IS NULL
        """,
    }

    results = {}

    for check_name, query in checks.items():
        cursor.execute(query)
        results[check_name] = int(cursor.fetchone()[0])

    return results


def classify_results(results):

    statuses = {}

    for name, count in results.items():

        if name in INFORMATIONAL_CHECKS:
            statuses[name] = "INFO"

        else:
            statuses[name] = "PASS" if count == 0 else "REVIEW"

    return statuses


def main():

    print("STEP 4 - Data Quality Validation")
    print("=" * 50)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if psycopg is None:
        raise RuntimeError(
            "psycopg is required to run database quality checks."
        )

    with psycopg.connect(
        **get_db_config(),
        connect_timeout=10
    ) as connection:

        with connection.cursor() as cursor:
            results = run_quality_checks(cursor)

    statuses = classify_results(results)

    print("\nDATA QUALITY RESULTS")
    print("=" * 50)

    for name, count in results.items():
        print(f"{name}: {count} [{statuses[name]}]")

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),

        "scope": {
            "country_code": "DE",
            "global_checks": [
                "Observations with no resolvable location (country unknown)",
                "Locations with unknown country",
            ],
        },

        "validation_results": results,

        "statuses": statuses,

        "status_definitions": {
            "INFO": "Informational database count; not a quality failure.",
            "PASS": "Validation check returned zero issues.",
            "REVIEW": "One or more records require investigation.",
        },

        "note": (
            "Germany-specific checks use country_code DE. "
            "Global checks include all countries and are reported separately. "
            "REVIEW identifies records requiring attention. "
            "It does not automatically mean that the entire dataset is invalid."
        ),
    }

    report_file = REPORTS_DIR / "data_quality_report.json"

    with open(report_file, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=4, ensure_ascii=False)

    print(f"\nReport saved to: {report_file}")
    print("Data quality validation completed.")


if __name__ == "__main__":
    main()
