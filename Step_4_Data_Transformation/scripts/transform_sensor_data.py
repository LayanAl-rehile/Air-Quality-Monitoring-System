import csv
import json
import math
import pandas as pd

from validation_schemas import measurement_schema
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def to_number(value):
    """Convert a value to a finite float; reject NaN and infinities."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None

    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None

    return number if math.isfinite(number) else None


def to_decimal(value, places=None):
    """Convert to a finite Decimal and optionally normalize precision."""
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


def is_valid_positive_id(value):
    """Check whether an ID is a positive integer."""
    if isinstance(value, bool) or value is None:
        return False

    if isinstance(value, int):
        return value > 0

    if isinstance(value, str):
        value = value.strip()
        return value.isascii() and value.isdecimal() and int(value) > 0

    return False


def normalize_timestamp(value):
    """Return a naive UTC datetime, matching Step 3's PostgreSQL convention."""
    if value is None or not str(value).strip():
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )
    except (ValueError, TypeError):
        return None

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)

    return parsed


def validate_timestamp(value):
    return normalize_timestamp(value) is not None


def measurement_key(source_version, record_id, measurement_type):
    """Return the source-specific measurement identity."""

    if source_version not in {"V1", "V2"}:
        return None

    if not is_valid_positive_id(record_id):
        return None

    if not isinstance(measurement_type, str):
        return None

    if not measurement_type.strip() or len(measurement_type) > 50:
        return None

    return (
        source_version,
        int(record_id),
        measurement_type
    )


def find_conflicting_measurements(raw_files):
    """Detect different finite values for the same measurement identity."""

    first_values = {}
    conflicting_keys = set()

    for file_path in raw_files:

        lower_name = file_path.name.lower()

        if "_v1_" in lower_name:
            source_version = "V1"
        elif "_v2_" in lower_name:
            source_version = "V2"
        else:
            continue

        try:
            with file_path.open(encoding="utf-8") as raw_file:
                records = json.load(raw_file)

        except (OSError, UnicodeError, json.JSONDecodeError):
            continue

        if not isinstance(records, list):
            continue

        for record in records:

            if not isinstance(record, dict):
                continue

            location = record.get("location") or {}

            if not isinstance(location, dict):
                continue

            if location.get("country") != "DE":
                continue

            measurements = record.get("sensordatavalues") or []

            if not isinstance(measurements, list):
                continue

            for measurement in measurements:

                if not isinstance(measurement, dict):
                    continue

                key = measurement_key(
                    source_version,
                    record.get("id"),
                    measurement.get("value_type")
                )

                value = to_decimal(measurement.get("value"))

                if key is None or value is None:
                    continue

                if key in conflicting_keys:
                    continue

                if key not in first_values:
                    first_values[key] = value

                elif first_values[key] != value:
                    conflicting_keys.add(key)

    return conflicting_keys


def transform_record(
    record,
    source_version=None,
    source_filename=None,
    conflicting_keys=None
):
    """Flatten one in-scope raw record into measurement rows."""

    location = record.get("location") or {}
    sensor = record.get("sensor") or {}

    if not isinstance(location, dict):
        location = {}

    if not isinstance(sensor, dict):
        sensor = {}

    sensor_type = sensor.get("sensor_type") or {}

    if not isinstance(sensor_type, dict):
        sensor_type = {}

    raw_latitude = to_number(location.get("latitude"))
    raw_longitude = to_number(location.get("longitude"))

    latitude = to_decimal(location.get("latitude"), "0.000001")
    longitude = to_decimal(location.get("longitude"), "0.000001")
    altitude = to_decimal(location.get("altitude"), "0.01")

    timestamp_value = record.get("timestamp")
    normalized_timestamp = normalize_timestamp(timestamp_value)

    common_data = {
        "record_id": record.get("id"),
        "sensor_id": sensor.get("id"),
        "timestamp": (
            normalized_timestamp.isoformat(sep=" ")
            if normalized_timestamp
            else timestamp_value
        ),
        "sampling_rate": to_number(record.get("sampling_rate")),
        "latitude": latitude,
        "longitude": longitude,
        "altitude": altitude,
        "country": location.get("country"),
        "sensor_type": sensor_type.get("name"),
        "manufacturer": sensor_type.get("manufacturer"),
        "source_version": source_version,
        "source_filename": source_filename,
    }

    measurements = record.get("sensordatavalues") or []

    if not isinstance(measurements, list):
        measurements = []

    rows = []

    for measurement in measurements:

        if not isinstance(measurement, dict):
            continue

        value = to_number(measurement.get("value"))
        measurement_type = measurement.get("value_type")
        issues = []

        record_id = record.get("id")

        if record_id is None or (
            isinstance(record_id, str) and not record_id.strip()
        ):
            issues.append("missing_record_id")
        elif not is_valid_positive_id(record_id):
            issues.append("invalid_record_id")

        sensor_id = sensor.get("id")

        if sensor_id is None or (
            isinstance(sensor_id, str) and not sensor_id.strip()
        ):
            issues.append("missing_sensor_id")
        elif not is_valid_positive_id(sensor_id):
            issues.append("invalid_sensor_id")

        if normalized_timestamp is None:
            issues.append("invalid_timestamp")

        if raw_latitude is None or not -90 <= raw_latitude <= 90:
            issues.append("invalid_latitude")

        if raw_longitude is None or not -180 <= raw_longitude <= 180:
            issues.append("invalid_longitude")

        if raw_latitude == 0 and raw_longitude == 0:
            issues.append("placeholder_coordinates")

        # Check coordinates after database precision normalization.
        if latitude is not None and longitude is not None:
            if latitude == 0 and longitude == 0:
                if "placeholder_coordinates" not in issues:
                    issues.append("placeholder_coordinates_after_rounding")

        raw_altitude = location.get("altitude")

        if (
            raw_altitude is not None
            and str(raw_altitude).strip()
            and altitude is None
        ):
            issues.append("invalid_altitude")

        raw_sampling_rate = record.get("sampling_rate")

        if (
            raw_sampling_rate is not None
            and str(raw_sampling_rate).strip()
            and common_data["sampling_rate"] is None
        ):
            issues.append("invalid_sampling_rate")

        if location.get("country") != "DE":
            issues.append("outside_project_country_scope")

        if value is None:
            issues.append("missing_or_non_finite_value")

        elif measurement_type in {"P1", "P2"} and (
            value < 0 or value > 1000
        ):
            # Conservative review flag, not an assertion that the sensor is faulty.
            # The upper threshold matches the dashboard's existing high-P1 alert.
            issues.append("pm_value_outside_review_range")

        if not measurement_type:
            issues.append("missing_measurement_type")

        elif len(str(measurement_type)) > 50:
            issues.append("measurement_type_exceeds_50_characters")

        if (
            common_data["sampling_rate"] is not None
            and common_data["sampling_rate"] < 0
        ):
            issues.append("negative_sampling_rate")

        key = measurement_key(
            source_version,
            record.get("id"),
            measurement_type
        )

        if conflicting_keys is not None and key in conflicting_keys:
            issues.append("conflicting_measurement_value")

        row = common_data.copy()
        row["measurement_id"] = measurement.get("id")
        row["measurement_type"] = measurement_type
        row["measurement_value"] = value
        row["quality_issues"] = ";".join(issues)
        row["quality_status"] = "valid" if not issues else "needs_review"

        rows.append(row)

    return rows


def transform_data():

    print("STEP 4 - Data Transformation")
    print("=" * 50)

    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw directory not found: {RAW_DIR}")

    raw_files = sorted(
        list(RAW_DIR.glob("sensor_community_v1_*.json"))
        + list(RAW_DIR.glob("sensor_community_v2_*.json"))
    )

    print("Scanning raw files for measurement conflicts...", flush=True)

    conflicting_keys = find_conflicting_measurements(raw_files)

    print(
        f"Conflicting measurement identities detected: {len(conflicting_keys)}",
        flush=True
    )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    output_file = PROCESSED_DIR / "cleaned_sensor_measurements.csv"
    quarantine_file = PROCESSED_DIR / "quarantined_pm_measurements.csv"

    fieldnames = [
        "record_id", "sensor_id", "timestamp", "sampling_rate",
        "latitude", "longitude", "altitude", "country", "sensor_type",
        "manufacturer", "measurement_id", "measurement_type",
        "measurement_value", "source_version", "source_filename",
        "quality_status", "quality_issues",
    ]

    total_records = total_measurements = valid_measurements = review_measurements = 0
    pm_review_measurements = 0
    skipped_out_of_scope = malformed_files = 0

    with open(
        output_file, "w", newline="", encoding="utf-8-sig"
    ) as csv_file, open(
        quarantine_file, "w", newline="", encoding="utf-8-sig"
    ) as quarantine_csv:

        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        quarantine_writer = csv.DictWriter(
            quarantine_csv,
            fieldnames=fieldnames
        )

        writer.writeheader()
        quarantine_writer.writeheader()

        for file_path in raw_files:

            lower_name = file_path.name.lower()

            if "_v1_" in lower_name:
                source_version = "V1"
            elif "_v2_" in lower_name:
                source_version = "V2"
            else:
                continue

            print(f"Processing: {file_path.name}")

            try:
                with open(file_path, "r", encoding="utf-8") as raw_file:
                    records = json.load(raw_file)

            except (OSError, UnicodeError, json.JSONDecodeError) as error:
                malformed_files += 1
                print(
                    f"WARNING: Skipped invalid JSON {file_path.name}: {error}"
                )
                continue

            if not isinstance(records, list):
                malformed_files += 1
                print(
                    f"WARNING: Skipped unexpected JSON format: {file_path.name}"
                )
                continue

            for record in records:

                if not isinstance(record, dict):
                    continue

                # Updated: safely handle missing or unexpected location structures.
                location = record.get("location")

                if (
                    not isinstance(location, dict)
                    or location.get("country") != "DE"
                ):
                    skipped_out_of_scope += 1
                    continue

                total_records += 1

                rows = transform_record(
                    record,
                    source_version,
                    file_path.name,
                    conflicting_keys=conflicting_keys
                )

                for row in rows:

                    writer.writerow(row)
                    total_measurements += 1

                    if row["quality_status"] == "valid":
                        valid_measurements += 1
                    else:
                        review_measurements += 1

                    if (
                        "pm_value_outside_review_range"
                        in row["quality_issues"].split(";")
                    ):
                        quarantine_writer.writerow(row)
                        pm_review_measurements += 1

    print("\nValidating transformed data with Pandera...")

    transformed_df = pd.read_csv(
        output_file,
        keep_default_na=False
    )

    measurement_schema.validate(transformed_df, lazy=True)

    print("Pandera schema validation passed.")

    print("\nTRANSFORMATION SUMMARY")
    print("=" * 50)

    print(f"Raw German records processed: {total_records}")
    print(f"Records skipped outside DE scope: {skipped_out_of_scope}")
    print(f"Malformed or unexpected files skipped: {malformed_files}")
    print(f"Measurements created: {total_measurements}")
    print(f"Valid measurements: {valid_measurements}")
    print(f"Measurements needing review: {review_measurements}")
    print(f"PM measurements routed to review queue: {pm_review_measurements}")

    print(f"Complete transformed output saved to: {output_file}")
    print(f"PM review queue saved to: {quarantine_file}")
    print("Data transformation completed.")


if __name__ == "__main__":
    transform_data()