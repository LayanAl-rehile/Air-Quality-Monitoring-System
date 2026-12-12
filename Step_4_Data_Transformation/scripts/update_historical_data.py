import json
import math
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

try:
    import psycopg
except ImportError:  # Allows pure helper tests without a local PostgreSQL driver.
    psycopg = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
STEP3_DIR = PROJECT_ROOT / "Step_3_Automated_Ingestion"
REPORT_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "reports"
sys.path.insert(0, str(STEP3_DIR))
from db_config import get_db_config

SOURCE_NAMES = {"v1": "Sensor.Community V1", "v2": "Sensor.Community V2"}


class RecordConflict(Exception):
    """Raised to roll back all writes for a record with conflicting identity."""


def decimal_value(value, places=None):
    """Return a finite Decimal or None; optionally normalize to DB precision."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            return None
        if places is not None:
            number = number.quantize(Decimal(places))
        return number
    except (InvalidOperation, ValueError, TypeError, ArithmeticError):
        return None


def to_number(value):
    """Compatibility helper used by tests and existing callers."""
    number = decimal_value(value)
    return float(number) if number is not None else None


def parse_timestamp(value):
    """Normalize ISO timestamps to naive UTC, matching Step 3/PostgreSQL."""
    if value is None or not str(value).strip():
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _as_positive_int(value):
    """Return a positive integer ID; reject floats, booleans and invalid values."""
    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value if value > 0 else None

    if isinstance(value, str):
        value = value.strip()

        if not value or not value.isascii() or not value.isdecimal():
            return None

        parsed = int(value)
        return parsed if parsed > 0 else None

    return None


def get_source_id(cursor, source_name):
    cursor.execute(
        "SELECT source_id FROM data_sources WHERE source_name = %s",
        (source_name,),
    )
    result = cursor.fetchone()
    if result is None:
        raise ValueError(f"Source not registered: {source_name}")
    return result[0]


def get_or_create_location(cursor, location):
    """Use the exact coordinate precision and scope used by Step 3."""
    raw_latitude = decimal_value(location.get("latitude"))
    raw_longitude = decimal_value(location.get("longitude"))
    raw_altitude = location.get("altitude")
    altitude = decimal_value(raw_altitude, "0.01")
    country = location.get("country")

    if country != "DE" or raw_latitude is None or raw_longitude is None:
        return None
    if not Decimal("-90") <= raw_latitude <= Decimal("90"):
        return None
    if not Decimal("-180") <= raw_longitude <= Decimal("180"):
        return None
    if raw_latitude == 0 and raw_longitude == 0:
        return None
    if raw_altitude is not None and str(raw_altitude).strip() and altitude is None:
        return None

    latitude = decimal_value(raw_latitude, "0.000001")
    longitude = decimal_value(raw_longitude, "0.000001")
    if latitude is None or longitude is None:
        return None
    if latitude == 0 and longitude == 0:
        return None

    cursor.execute(
        """
        SELECT location_id
        FROM locations
        WHERE latitude = %s
          AND longitude = %s
          AND altitude IS NOT DISTINCT FROM %s
          AND country_code = 'DE'
        ORDER BY location_id
        LIMIT 1
        """,
        (latitude, longitude, altitude),
    )
    result = cursor.fetchone()
    if result:
        return result[0]

    cursor.execute(
        """
        INSERT INTO locations (latitude, longitude, altitude, country_code)
        VALUES (%s, %s, %s, 'DE')
        RETURNING location_id
        """,
        (latitude, longitude, altitude),
    )
    return cursor.fetchone()[0]


def upsert_sensor(cursor, record, source_id, location_id, issues=None, filename=None):
    """Insert a sensor once; preserve its existing metadata/location on conflict."""
    sensor = record.get("sensor") or {}
    sensor_type = sensor.get("sensor_type") or {}
    external_sensor_id = _as_positive_int(sensor.get("id"))
    if external_sensor_id is None:
        return None

    sensor_type_name = sensor_type.get("name")
    manufacturer = sensor_type.get("manufacturer")
    if sensor_type_name is not None and len(str(sensor_type_name)) > 100:
        if issues is not None:
            issues.append({"file": filename, "record_id": record.get("id"), "reason": "sensor_type_exceeds_100_characters"})
        return None
    if manufacturer is not None and len(str(manufacturer)) > 100:
        if issues is not None:
            issues.append({"file": filename, "record_id": record.get("id"), "reason": "manufacturer_exceeds_100_characters"})
        return None

    cursor.execute(
        """
        INSERT INTO sensors (
            external_sensor_id, sensor_type, manufacturer, location_id, source_id
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (external_sensor_id, source_id) DO NOTHING
        """,
        (external_sensor_id, sensor_type_name, manufacturer, location_id, source_id),
    )
    cursor.execute(
        """
        SELECT sensor_id, sensor_type, manufacturer, location_id
        FROM sensors
        WHERE external_sensor_id = %s AND source_id = %s
        """,
        (external_sensor_id, source_id),
    )
    saved = cursor.fetchone()
    if saved is None:
        return None

    sensor_id, saved_type, saved_manufacturer, saved_location_id = saved
    if issues is not None:
        if saved_location_id is not None and location_id is not None and saved_location_id != location_id:
            issues.append({
                "file": filename,
                "record_id": record.get("id"),
                "reason": "sensor_location_differs_from_registered_location",
                "details": {"stored_location_id": saved_location_id, "incoming_location_id": location_id},
            })
        if saved_type != sensor_type_name or saved_manufacturer != manufacturer:
            issues.append({
                "file": filename,
                "record_id": record.get("id"),
                "reason": "sensor_metadata_differs_from_registered_metadata",
            })
    return sensor_id


def upsert_observation(cursor, record, sensor_id, source_id, location_id, issues=None, filename=None):
    """Insert or safely reuse an observation without overwriting its identity."""
    observed_at = parse_timestamp(record.get("timestamp"))
    external_record_id = _as_positive_int(record.get("id"))
    sampling_rate = decimal_value(record.get("sampling_rate"))
    if observed_at is None or external_record_id is None:
        return None

    cursor.execute(
        """
        SELECT o.observation_id, o.observed_at, o.location_id,
               s.external_sensor_id, o.sampling_rate, s.source_id
        FROM observations o
        JOIN sensors s ON s.sensor_id = o.sensor_id
        WHERE o.external_record_id = %s AND o.source_id = %s
        """,
        (external_record_id, source_id),
    )
    existing = cursor.fetchone()

    if existing is not None:
        (observation_id, saved_time, saved_location_id,
         saved_external_sensor_id, saved_sampling_rate, saved_sensor_source_id) = existing
        incoming_sensor_id = _as_positive_int((record.get("sensor") or {}).get("id"))
        if (saved_time != observed_at or saved_external_sensor_id != incoming_sensor_id
                or saved_sensor_source_id != source_id):
            if issues is not None:
                issues.append({
                    "file": filename,
                    "record_id": external_record_id,
                    "reason": "observation_identity_conflict",
                    "details": {
                        "stored_timestamp": str(saved_time),
                        "incoming_timestamp": str(observed_at),
                        "stored_sensor_external_id": saved_external_sensor_id,
                        "incoming_sensor_external_id": incoming_sensor_id,
                    },
                })
            return None

        # Backfill only a genuinely missing observation location.
        if saved_location_id is None and location_id is not None:
            cursor.execute(
                "UPDATE observations SET location_id = %s WHERE observation_id = %s AND location_id IS NULL",
                (location_id, observation_id),
            )
        elif saved_location_id is not None and location_id is not None and saved_location_id != location_id:
            if issues is not None:
                issues.append({
                    "file": filename,
                    "record_id": external_record_id,
                    "reason": "observation_location_conflict_preserved_existing",
                    "details": {"stored_location_id": saved_location_id, "incoming_location_id": location_id},
                })
        if saved_sampling_rate != sampling_rate and issues is not None:
            issues.append({
                "file": filename,
                "record_id": external_record_id,
                "reason": "sampling_rate_differs_from_stored_observation",
            })
        return observation_id

    cursor.execute(
        """
        INSERT INTO observations (
            external_record_id, sensor_id, source_id, observed_at, sampling_rate, location_id
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (external_record_id, source_id) DO NOTHING
        RETURNING observation_id
        """,
        (external_record_id, sensor_id, source_id, observed_at, sampling_rate, location_id),
    )
    inserted = cursor.fetchone()
    if inserted:
        return inserted[0]

    # A concurrent insert won the race. Re-read and apply the same identity checks.
    return upsert_observation(cursor, record, sensor_id, source_id, location_id, issues, filename)


def upsert_measurements(cursor, record, observation_id, issues=None, filename=None):
    """Insert new measurement types; never silently overwrite stored values."""
    measurements = record.get("sensordatavalues") or []
    if not isinstance(measurements, list):
        if issues is not None:
            issues.append({"file": filename, "record_id": record.get("id"), "reason": "invalid_measurements_structure"})
        return 0

    inserted_count = 0
    for measurement in measurements:
        if not isinstance(measurement, dict):
            continue
        measurement_type = measurement.get("value_type")
        if not measurement_type:
            if issues is not None:
                issues.append({"file": filename, "record_id": record.get("id"), "reason": "missing_measurement_type"})
            continue
        measurement_type = str(measurement_type)
        if len(measurement_type) > 50:
            if issues is not None:
                issues.append({"file": filename, "record_id": record.get("id"), "reason": "measurement_type_exceeds_50_characters", "details": measurement_type})
            continue

        measurement_value = decimal_value(measurement.get("value"))
        if measurement_value is None:
            if issues is not None:
                issues.append({
                    "file": filename,
                    "record_id": record.get("id"),
                    "reason": "missing_or_non_finite_measurement_value",
                    "details": {"type": measurement_type, "value": str(measurement.get("value"))},
                })
            continue

        cursor.execute(
            """
            INSERT INTO measurements (observation_id, measurement_type, measurement_value)
            VALUES (%s, %s, %s)
            ON CONFLICT (observation_id, measurement_type) DO NOTHING
            RETURNING measurement_id
            """,
            (observation_id, measurement_type, measurement_value),
        )
        inserted = cursor.fetchone()
        if inserted:
            inserted_count += 1
            continue

        cursor.execute(
            "SELECT measurement_value FROM measurements WHERE observation_id = %s AND measurement_type = %s",
            (observation_id, measurement_type),
        )
        saved = cursor.fetchone()
        if saved is None or saved[0] != measurement_value:
            if issues is not None:
                issues.append({
                    "file": filename,
                    "record_id": record.get("id"),
                    "reason": "conflicting_measurement_value_preserved_existing",
                    "details": {
                        "type": measurement_type,
                        "existing": str(saved[0]) if saved else None,
                        "incoming": str(measurement_value),
                    },
                })
    return inserted_count


def _validate_record(record):
    """Validate required fields before creating related database rows."""
    if _as_positive_int(record.get("id")) is None:
        return "missing_or_invalid_record_id"
    sensor = record.get("sensor") or {}
    if not isinstance(sensor, dict) or _as_positive_int(sensor.get("id")) is None:
        return "missing_or_invalid_sensor_id"
    if parse_timestamp(record.get("timestamp")) is None:
        return "invalid_timestamp"
    location = record.get("location") or {}
    if not isinstance(location, dict):
        return "invalid_location_structure"
    raw_lat = decimal_value(location.get("latitude"))
    raw_lon = decimal_value(location.get("longitude"))
    if raw_lat is None or raw_lon is None:
        return "missing_or_invalid_coordinates"
    if not Decimal("-90") <= raw_lat <= Decimal("90") or not Decimal("-180") <= raw_lon <= Decimal("180"):
        return "coordinates_out_of_range"
    if raw_lat == 0 and raw_lon == 0:
        return "placeholder_coordinates"
    normalized_lat = decimal_value(raw_lat, "0.000001")
    normalized_lon = decimal_value(raw_lon, "0.000001")
    if normalized_lat is None or normalized_lon is None:
        return "coordinates_cannot_be_normalized_to_database_precision"
    if normalized_lat == 0 and normalized_lon == 0:
        return "placeholder_coordinates_after_rounding"
    if location.get("country") != "DE":
        return "outside_project_country_scope"
    raw_altitude = location.get("altitude")
    if raw_altitude is not None and str(raw_altitude).strip() and decimal_value(raw_altitude, "0.01") is None:
        return "invalid_altitude"
    raw_sampling = record.get("sampling_rate")
    sampling_rate = decimal_value(raw_sampling)
    if raw_sampling is not None and str(raw_sampling).strip() and sampling_rate is None:
        return "invalid_sampling_rate"
    if sampling_rate is not None and sampling_rate < 0:
        return "negative_sampling_rate"

    measurements = record.get("sensordatavalues")

    if "sensordatavalues" not in record or measurements is None:
        return "missing_measurements_structure"

    if not isinstance(measurements, list):
        return "invalid_measurements_structure"

    if not measurements:
        return "empty_measurements_list"

    has_valid_measurement = False

    for measurement in measurements:
        if not isinstance(measurement, dict):
            continue

        measurement_type = measurement.get("value_type")

        if not measurement_type:
            continue

        measurement_type = str(measurement_type)

        if len(measurement_type) > 50:
            continue

        measurement_value = decimal_value(measurement.get("value"))

        if measurement_value is None:
            continue

        has_valid_measurement = True
        break

    if not has_valid_measurement:
        return "no_valid_measurements"

    return None

def update_historical_data():
    print("STEP 4 - Historical Data Update")
    print("=" * 50)
    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw directory not found: {RAW_DIR}")

    raw_files = sorted(RAW_DIR.glob("sensor_community_*.json"))
    if not raw_files:
        raise FileNotFoundError("No Sensor.Community files found.")

    summary = {
        "files_seen": 0,
        "records_processed": 0,
        "measurements_inserted": 0,
        "records_skipped": 0,
        "issues": [],
    }
    if psycopg is None:
        raise RuntimeError("psycopg is required to run the historical database update.")
    db_config = get_db_config()

    # Autocommit + per-record transaction isolates a bad record without
    # rolling back previously successful independent records.
    with psycopg.connect(**db_config, connect_timeout=10, autocommit=True) as connection:
        with connection.cursor() as cursor:
            for file_path in raw_files:
                filename = file_path.name.lower()
                if "_v1_" in filename:
                    source_name = SOURCE_NAMES["v1"]
                elif "_v2_" in filename:
                    source_name = SOURCE_NAMES["v2"]
                else:
                    continue

                try:
                    with open(file_path, "r", encoding="utf-8") as raw_file:
                        records = json.load(raw_file)
                except (OSError, UnicodeError, json.JSONDecodeError) as error:
                    summary["issues"].append({"file": file_path.name, "reason": "invalid_json_file", "details": str(error)})
                    continue
                if not isinstance(records, list):
                    summary["issues"].append({"file": file_path.name, "reason": "unexpected_json_top_level_type"})
                    continue

                summary["files_seen"] += 1
                source_id = get_source_id(cursor, source_name)
                print(f"Updating from: {file_path.name}")

                for record in records:
                    if not isinstance(record, dict):
                        summary["records_skipped"] += 1
                        summary["issues"].append({"file": file_path.name, "reason": "record_not_object"})
                        continue

                    validation_error = _validate_record(record)
                    if validation_error:
                        summary["records_skipped"] += 1
                        summary["issues"].append({"file": file_path.name, "record_id": record.get("id"), "reason": validation_error})
                        continue

                    try:
                        with connection.transaction():
                            location_id = get_or_create_location(cursor, record.get("location") or {})
                            if location_id is None:
                                raise ValueError("Location could not be resolved")
                            sensor_id = upsert_sensor(cursor, record, source_id, location_id, summary["issues"], file_path.name)
                            if sensor_id is None:
                                raise ValueError("Sensor could not be resolved")
                            observation_id = upsert_observation(cursor, record, sensor_id, source_id, location_id, summary["issues"], file_path.name)
                            if observation_id is None:
                                raise RecordConflict("Observation identity conflict; existing row preserved")
                            inserted = upsert_measurements(cursor, record, observation_id, summary["issues"], file_path.name)
                            summary["records_processed"] += 1
                            summary["measurements_inserted"] += inserted
                    except RecordConflict as error:
                        summary["records_skipped"] += 1
                        summary["issues"].append({"file": file_path.name, "record_id": record.get("id"), "reason": "record_transaction_rolled_back", "details": str(error)})
                    except Exception as error:
                        summary["records_skipped"] += 1
                        summary["issues"].append({"file": file_path.name, "record_id": record.get("id"), "reason": "database_record_error", "details": str(error)})

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_file = REPORT_DIR / "historical_update_report.json"
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": {"country_code": "DE", "raw_snapshot_policy": "all valid V1/V2 snapshots; repeatable insert-only conflict handling"},
        "summary": {key: value for key, value in summary.items() if key != "issues"},
        "issue_count": len(summary["issues"]),
        "issues": summary["issues"],
    }
    with open(report_file, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=2, ensure_ascii=False)

    print("\nHISTORICAL UPDATE SUMMARY")
    print("=" * 50)
    print(f"Files processed: {summary['files_seen']}")
    print(f"Records processed: {summary['records_processed']}")
    print(f"Measurements inserted: {summary['measurements_inserted']}")
    print(f"Records skipped: {summary['records_skipped']}")
    print(f"Issues recorded: {len(summary['issues'])}")
    print(f"Report saved to: {report_file}")


if __name__ == "__main__":
    update_historical_data()
