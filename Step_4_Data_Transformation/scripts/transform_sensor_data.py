import json
import csv
from pathlib import Path
from datetime import datetime, timezone

# Project directories
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def to_number(value):
    """Convert a value to a number safely."""
    if value is None or str(value).strip() == "":
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def validate_timestamp(value):
    """Check whether the timestamp can be parsed."""
    if not value:
        return False

    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def transform_record(record):
    """Flatten one raw record into measurement rows."""

    location = record.get("location") or {}
    sensor = record.get("sensor") or {}
    sensor_type = sensor.get("sensor_type") or {}

    latitude = to_number(location.get("latitude"))
    longitude = to_number(location.get("longitude"))
    timestamp = record.get("timestamp")

    common_data = {
        "record_id": record.get("id"),
        "sensor_id": sensor.get("id"),
        "timestamp": timestamp,
        "sampling_rate": to_number(record.get("sampling_rate")),
        "latitude": latitude,
        "longitude": longitude,
        "altitude": to_number(location.get("altitude")),
        "country": location.get("country"),
        "sensor_type": sensor_type.get("name"),
        "manufacturer": sensor_type.get("manufacturer"),
    }

    measurements = record.get("sensordatavalues") or []

    if not isinstance(measurements, list):
        measurements = []

    rows = []

    for measurement in measurements:

        if not isinstance(measurement, dict):
            continue

        value = to_number(measurement.get("value"))

        row = common_data.copy()
        row["measurement_id"] = measurement.get("id")
        row["measurement_type"] = measurement.get("value_type")
        row["measurement_value"] = value

        issues = []

        if not row["record_id"]:
            issues.append("missing_record_id")

        if not row["sensor_id"]:
            issues.append("missing_sensor_id")

        if not validate_timestamp(timestamp):
            issues.append("invalid_timestamp")

        if latitude is None or not -90 <= latitude <= 90:
            issues.append("invalid_latitude")

        if longitude is None or not -180 <= longitude <= 180:
            issues.append("invalid_longitude")

        if value is None:
            issues.append("missing_or_non_numeric_value")

        row["quality_issues"] = ";".join(issues)
        row["quality_status"] = "valid" if not issues else "needs_review"

        rows.append(row)

    return rows


def transform_data():

    print("STEP 4 - Data Transformation")
    print("=" * 50)

    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw directory not found: {RAW_DIR}")

    raw_files = list(RAW_DIR.glob("sensor_community_*.json"))

    if not raw_files:
        raise FileNotFoundError("No Sensor.Community JSON files found.")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    output_file = PROCESSED_DIR / "cleaned_sensor_measurements.csv"

    fieldnames = [
        "record_id",
        "sensor_id",
        "timestamp",
        "sampling_rate",
        "latitude",
        "longitude",
        "altitude",
        "country",
        "sensor_type",
        "manufacturer",
        "measurement_id",
        "measurement_type",
        "measurement_value",
        "quality_status",
        "quality_issues",
    ]

    total_records = 0
    total_measurements = 0
    valid_measurements = 0
    review_measurements = 0

    with open(output_file, "w", newline="", encoding="utf-8-sig") as csv_file:

        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()

        for file_path in raw_files:

            print(f"Processing: {file_path.name}")

            with open(file_path, "r", encoding="utf-8") as raw_file:
                records = json.load(raw_file)

            if not isinstance(records, list):
                print("Skipped: unexpected JSON format.")
                continue

            for record in records:

                if not isinstance(record, dict):
                    continue

                total_records += 1

                rows = transform_record(record)

                for row in rows:
                    writer.writerow(row)
                    total_measurements += 1

                    if row["quality_status"] == "valid":
                        valid_measurements += 1
                    else:
                        review_measurements += 1

    print("\nTRANSFORMATION SUMMARY")
    print("=" * 50)
    print(f"Raw records processed: {total_records}")
    print(f"Measurements created: {total_measurements}")
    print(f"Valid measurements: {valid_measurements}")
    print(f"Measurements needing review: {review_measurements}")
    print(f"\nOutput saved to: {output_file}")
    print("\nData transformation completed successfully.")


if __name__ == "__main__":
    transform_data()