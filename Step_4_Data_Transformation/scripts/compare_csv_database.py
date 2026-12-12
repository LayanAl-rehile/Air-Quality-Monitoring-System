
import os
import sys
from pathlib import Path
from getpass import getpass

import pandas as pd


# ==================================================
# 1. Project paths
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

STEP3_PATH = PROJECT_ROOT / "Step_3_Automated_Ingestion"

CSV_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "cleaned_sensor_measurements.csv"
)

if not CSV_PATH.exists():
    raise FileNotFoundError(f"CSV file not found: {CSV_PATH}")

if not STEP3_PATH.exists():
    raise FileNotFoundError(f"Step 3 folder not found: {STEP3_PATH}")

# Import database configuration only.
# No Step 3 ingestion scripts are executed.
sys.path.insert(0, str(STEP3_PATH))


# ==================================================
# 2. Read CSV data
# ==================================================

print("Reading cleaned CSV...")

df = pd.read_csv(
    CSV_PATH,
    dtype={
        "record_id": "string",
        "source_version": "string",
        "measurement_type": "string",
    },
    low_memory=False,
)

required_columns = {
    "record_id",
    "source_version",
    "measurement_type",
}

missing_columns = required_columns - set(df.columns)

if missing_columns:
    raise ValueError(
        f"Missing CSV columns: {missing_columns}"
    )


def normalize_identity(version, record_id, measurement_type):
    return (
        str(version).strip().lower(),
        str(record_id).strip(),
        str(measurement_type).strip().lower(),
    )


csv_rows = df.dropna(
    subset=[
        "record_id",
        "source_version",
        "measurement_type",
    ]
)

csv_identities = {
    normalize_identity(version, record_id, measurement_type)
    for version, record_id, measurement_type in zip(
        csv_rows["source_version"],
        csv_rows["record_id"],
        csv_rows["measurement_type"],
    )
    if str(version).strip().lower() in ("v1", "v2")
}

print("\n========== CSV SUMMARY ==========")
print("CSV total rows:", len(df))
print("CSV unique identities:", len(csv_identities))


# ==================================================
# 3. Connect to PostgreSQL (READ ONLY)
# ==================================================

os.environ["AIR_QUALITY_DB_USER"] = "postgres"

os.environ["AIR_QUALITY_DB_PASSWORD"] = getpass(
    "Enter PostgreSQL password: "
)

from db_config import get_db_config
import psycopg2


conn = psycopg2.connect(**get_db_config())

try:
    # Enforce read-only mode
    conn.set_session(
        readonly=True,
        autocommit=False,
    )

    print("\nDatabase connected in READ-ONLY mode.")

    with conn.cursor() as cur:

        cur.execute("""
            SELECT
                LOWER(TRIM(ds.api_version)) AS api_version,
                o.external_record_id,
                m.measurement_type
            FROM measurements AS m
            JOIN observations AS o
                ON m.observation_id = o.observation_id
            JOIN data_sources AS ds
                ON o.source_id = ds.source_id
            JOIN locations AS l
                ON o.location_id = l.location_id
            WHERE LOWER(ds.source_name)
                    LIKE 'sensor.community%'
              AND LOWER(TRIM(ds.api_version))
                    IN ('v1', 'v2')
              AND l.country_code = 'DE'
              AND o.external_record_id IS NOT NULL
              AND m.measurement_type IS NOT NULL;
        """)

        db_rows = cur.fetchall()

    db_identities = {
        normalize_identity(version, record_id, measurement_type)
        for version, record_id, measurement_type in db_rows
    }

    print("\n========== DATABASE SUMMARY ==========")
    print("Database unique identities:", len(db_identities))

    # ==================================================
    # 4. Sample identities for diagnosis
    # ==================================================

    print("\n========== SAMPLE IDENTITIES ==========")

    print("\nCSV samples:")
    for item in sorted(csv_identities)[:5]:
        print(item)

    print("\nDatabase samples:")
    for item in sorted(db_identities)[:5]:
        print(item)

    # ==================================================
    # 5. Compare identities
    # ==================================================

    matched = csv_identities & db_identities

    csv_only = csv_identities - db_identities

    db_only = db_identities - csv_identities

    print("\n========== RECONCILIATION RESULTS ==========")

    print("CSV unique identities:", len(csv_identities))
    print("Database unique identities:", len(db_identities))
    print("Matched identities:", len(matched))
    print("CSV only:", len(csv_only))
    print("Database only:", len(db_only))

    # ==================================================
    # 6. Results by version
    # ==================================================

    print("\n========== RESULTS BY VERSION ==========")

    for version in ("v1", "v2"):

        csv_version = {
            item
            for item in csv_identities
            if item[0] == version
        }

        db_version = {
            item
            for item in db_identities
            if item[0] == version
        }

        print(f"\n{version.upper()}")

        print("CSV:", len(csv_version))

        print("Database:", len(db_version))

        print("Matched:", len(csv_version & db_version))

        print("CSV only:", len(csv_version - db_version))

        print("Database only:", len(db_version - csv_version))

    print("\n============================================")

finally:
    conn.rollback()
    conn.close()

    print("\nDatabase connection closed safely.")
