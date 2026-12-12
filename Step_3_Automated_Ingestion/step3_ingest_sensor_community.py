
# STEP 3 - Sensor.Community Database Ingestion
# Purpose: Insert V1 and V2 sensor data into PostgreSQL.
# Uses the extended Step 2 schema with observation-level locations.

import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg

from db_config import get_db_config
from step3_validation import coordinates_are_valid, sampling_rate_is_valid


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORT_DIR = Path(__file__).resolve().parent / "reports"


SOURCES = {
    "v1": "Sensor.Community V1",
    "v2": "Sensor.Community V2",
}


def decimal_value(value, places=None):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None

    number = Decimal(str(value))

    if not number.is_finite():
        raise ValueError("Non-finite numeric value")

    if places is not None:
        number = number.quantize(Decimal(places))

    return number


def parse_timestamp(value):
    timestamp = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if timestamp.tzinfo is not None:
        timestamp = timestamp.astimezone(
            timezone.utc
        ).replace(tzinfo=None)

    return timestamp


def add_issue(issues, filename, record_id, reason, details=None):
    issues.append({
        "file": filename,
        "record_id": record_id,
        "reason": reason,
        "details": details,
    })


def get_location_id(cursor, location):

    latitude = decimal_value(
        location["latitude"], "0.000001"
    )
    longitude = decimal_value(
        location["longitude"], "0.000001"
    )
    altitude = decimal_value(
        location.get("altitude"), "0.01"
    )

    cursor.execute(
        """
        SELECT location_id
        FROM locations
        WHERE latitude = %s
          AND longitude = %s
          AND altitude IS NOT DISTINCT FROM %s
          AND country_code = 'DE'
        LIMIT 1
        """,
        (latitude, longitude, altitude)
    )

    existing = cursor.fetchone()

    if existing:
        return existing[0]

    cursor.execute(
        """
        INSERT INTO locations
            (latitude, longitude, altitude, country_code)
        VALUES (%s, %s, %s, 'DE')
        RETURNING location_id
        """,
        (latitude, longitude, altitude)
    )

    return cursor.fetchone()[0]


def get_sensor_id(cursor, record, source_id, location_id):

    sensor = record["sensor"]
    sensor_type = sensor.get("sensor_type") or {}

    external_id = int(sensor["id"])

    cursor.execute(
        """
        INSERT INTO sensors
            (external_sensor_id, sensor_type,
             manufacturer, location_id, source_id)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (external_sensor_id, source_id)
        DO NOTHING
        """,
        (
            external_id,
            sensor_type.get("name"),
            sensor_type.get("manufacturer"),
            location_id,
            source_id,
        )
    )

    cursor.execute(
        """
        SELECT sensor_id, source_id
        FROM sensors
        WHERE external_sensor_id = %s
          AND source_id = %s
        """,
        (external_id, source_id)
    )

    saved = cursor.fetchone()

    if saved is None:
        raise ValueError("Sensor could not be retrieved")

    sensor_id, saved_source = saved

    if saved_source != source_id:
        raise ValueError("Sensor source mismatch")

    return sensor_id


def ingest_record(cursor, record, source_id, filename, issues):

    record_id = int(record["id"])
    external_sensor_id = int(record["sensor"]["id"])
    observed_at = parse_timestamp(record["timestamp"])

    # Validate coordinates before ingestion.
    location = record.get("location") or {}

    latitude = decimal_value(location.get("latitude"))
    longitude = decimal_value(location.get("longitude"))

    normalized_latitude = decimal_value(location.get("latitude"), "0.000001")
    normalized_longitude = decimal_value(location.get("longitude"), "0.000001")
    if not coordinates_are_valid(
        latitude, longitude, normalized_latitude, normalized_longitude
    ):
        add_issue(
            issues,
            filename,
            record_id,
            "Invalid or placeholder coordinates",
            {
                "latitude": location.get("latitude"),
                "longitude": location.get("longitude"),
            }
        )
        return 0, 0

    sampling_rate = decimal_value(record.get("sampling_rate"))
    if not sampling_rate_is_valid(sampling_rate):
        add_issue(
            issues,
            filename,
            record_id,
            "Negative sampling rate",
            str(sampling_rate)
        )
        return 0, 0

    # Check whether this observation already exists.
    cursor.execute(
        """
        SELECT
            o.observation_id,
            o.observed_at,
            o.source_id,
            o.location_id,
            s.external_sensor_id,
            s.source_id
        FROM observations o
        JOIN sensors s ON o.sensor_id = s.sensor_id
        WHERE o.external_record_id = %s
          AND o.source_id = %s
        """,
        (record_id, source_id)
    )

    existing = cursor.fetchone()
    new_observation = 0

    if existing:

        (
            observation_id,
            saved_time,
            observation_source,
            saved_location_id,
            saved_external_sensor,
            sensor_source,
        ) = existing

        # Validate observation identity.
        if (
            saved_time != observed_at
            or saved_external_sensor != external_sensor_id
            or observation_source != source_id
            or sensor_source != source_id
        ):
            add_issue(
                issues,
                filename,
                record_id,
                "Observation identity conflict",
                "Timestamp, sensor, or source mismatch"
            )
            return 0, 0

        # Preserve existing observation locations.
        # Backfill only when an older observation has no location.
        if saved_location_id is None:

            location_id = get_location_id(
                cursor, location
            )

            cursor.execute(
                """
                UPDATE observations
                SET location_id = %s
                WHERE observation_id = %s
                  AND location_id IS NULL
                """,
                (location_id, observation_id)
            )

        else:

            # Check whether the incoming location differs.
            incoming_location_id = get_location_id(
                cursor, location
            )

            if saved_location_id != incoming_location_id:
                add_issue(
                    issues,
                    filename,
                    record_id,
                    "Observation location differs from the stored location",
                    {
                        "stored_location_id": saved_location_id,
                        "incoming_location_id": incoming_location_id,
                    }
                )

    else:

        # Get the location belonging to this observation.
        location_id = get_location_id(
            cursor, location
        )

        # A sensor may have observations at different locations.
        sensor_id = get_sensor_id(
            cursor, record, source_id, location_id
        )

        cursor.execute(
            """
            INSERT INTO observations
                (external_record_id, sensor_id,
                 source_id, observed_at, sampling_rate,
                 location_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (external_record_id, source_id)
            DO NOTHING
            RETURNING observation_id
            """,
            (
                record_id,
                sensor_id,
                source_id,
                observed_at,
                sampling_rate,
                location_id,
            )
        )

        inserted = cursor.fetchone()

        if inserted:
            observation_id = inserted[0]
            new_observation = 1
        else:
            raise ValueError(
                "Observation already exists; identity needs rechecking"
            )

    new_measurements = 0

    for item in record.get("sensordatavalues") or []:

        measurement_type = item.get("value_type")
        raw_value = item.get("value")

        if not measurement_type or raw_value is None:
            continue

        if len(measurement_type) > 50:
            add_issue(
                issues,
                filename,
                record_id,
                "Measurement type exceeds database limit",
                measurement_type
            )
            continue

        try:
            measurement_value = decimal_value(raw_value)

        except (ValueError, TypeError, ArithmeticError):
            add_issue(
                issues,
                filename,
                record_id,
                "Invalid measurement value",
                {
                    "type": measurement_type,
                    "value": str(raw_value),
                }
            )
            continue

        cursor.execute(
            """
            INSERT INTO measurements
                (observation_id,
                 measurement_type,
                 measurement_value)
            VALUES (%s, %s, %s)
            ON CONFLICT (observation_id, measurement_type)
            DO NOTHING
            RETURNING measurement_id
            """,
            (
                observation_id,
                measurement_type,
                measurement_value,
            )
        )

        inserted = cursor.fetchone()

        if inserted:
            new_measurements += 1
            continue

        cursor.execute(
            """
            SELECT measurement_value
            FROM measurements
            WHERE observation_id = %s
              AND measurement_type = %s
            """,
            (observation_id, measurement_type)
        )

        saved = cursor.fetchone()

        if saved is None or saved[0] != measurement_value:
            add_issue(
                issues,
                filename,
                record_id,
                "Conflicting measurement value",
                {
                    "type": measurement_type,
                    "existing": str(saved[0]) if saved else None,
                    "incoming": str(measurement_value),
                }
            )

    return new_observation, new_measurements


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum German records per source"
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all saved snapshots instead of only the latest"
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be greater than zero")

    print("STEP 3 - Sensor.Community Database Ingestion")
    print("=" * 55)

    issues = []
    summary = {}

    with psycopg.connect(
        **get_db_config(),
        connect_timeout=10,
        autocommit=True
    ) as connection:

        with connection.cursor() as cursor:

            for version, source_name in SOURCES.items():

                cursor.execute(
                    """
                    SELECT source_id
                    FROM data_sources
                    WHERE source_name = %s
                    """,
                    (source_name,)
                )

                result = cursor.fetchone()

                if result is None:
                    raise RuntimeError(
                        f"Source not registered: {source_name}"
                    )

                source_id = result[0]

                files = sorted(
                    RAW_DIR.glob(
                        f"sensor_community_{version}_*.json"
                    )
                )

                if not files:
                    raise FileNotFoundError(
                        f"No raw Sensor.Community {version.upper()} "
                        f"snapshots found in {RAW_DIR}"
                    )

                if not args.all:
                    files = files[-1:]

                counts = {
                    "processed": 0,
                    "observations": 0,
                    "measurements": 0,
                    "errors": 0,
                }

                print(f"\nProcessing {version.upper()} ...", flush=True)

                for file_path in files:
                    
                    try:
                        with open(file_path, encoding="utf-8") as file:
                            records = json.load(file)
                    except (OSError, UnicodeError, json.JSONDecodeError) as error:
                            counts["errors"] += 1
                            print(
                                f"WARNING: Skipping invalid JSON file: {file_path.name} - {error}",
                                flush=True
                                )
                            continue
                    if not isinstance(records, list):
                            counts["errors"] += 1
                            print(
                                f"WARNING: Unexpected JSON format: {file_path.name}",
                                flush=True
                                )
                            continue

                    for record in records:

                        # Germany is the current analysis scope.
                        location = record.get("location") or {}

                        if location.get("country") != "DE":
                            continue

                        if (
                            args.limit is not None
                            and counts["processed"] >= args.limit
                        ):
                            break

                        counts["processed"] += 1

                        try:
                            # Commit each record atomically.
                            with connection.transaction():

                                new_obs, new_meas = ingest_record(
                                    cursor,
                                    record,
                                    source_id,
                                    file_path.name,
                                    issues
                                )

                            counts["observations"] += new_obs
                            counts["measurements"] += new_meas

                        except Exception as error:

                            counts["errors"] += 1

                            add_issue(
                                issues,
                                file_path.name,
                                record.get("id"),
                                "Database insertion error",
                                str(error)
                            )

                    if (
                        args.limit is not None
                        and counts["processed"] >= args.limit
                    ):
                        break

                summary[version] = counts

                print(
                    f"Processed records: {counts['processed']}",
                    flush=True
                )
                print(
                    f"New observations: {counts['observations']}",
                    flush=True
                )
                print(
                    f"New measurements: {counts['measurements']}",
                    flush=True
                )
                print(
                    f"Insertion errors: {counts['errors']}",
                    flush=True
                )

    # Save a report without modifying the original JSON files.
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report_name = (
        "step3_ingestion_report_"
        + datetime.now(timezone.utc).strftime(
            "%Y%m%d_%H%M%S_%f"
        )
        + ".json"
    )

    report_path = REPORT_DIR / report_name

    with open(report_path, "w", encoding="utf-8") as file:

        json.dump(
            {
                "step": "Step 3",
                "summary": summary,
                "issues": issues,
            },
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"\nIssues recorded: {len(issues)}", flush=True)
    print(f"Report saved: {report_path}", flush=True)

    database_errors = sum(
        counts.get("errors", 0)
        for counts in summary.values()
    )

    if database_errors:
        print(
            f"STEP 3 - Ingestion finished with {database_errors} "
            "database insertion error(s).",
            flush=True,
        )
        raise SystemExit(1)

    print(
        "\nSTEP 3 - Ingestion completed.",
        flush=True
    )


if __name__ == "__main__":
    main()
