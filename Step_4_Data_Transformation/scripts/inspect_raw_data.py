
import json
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

RAW_PATTERNS = [
    "sensor_community_v1_*.json",
    "sensor_community_v2_*.json",
]


def inspect_raw_data():

    print("STEP 4 - Raw Data Inspection")
    print("=" * 50)

    if not RAW_DIR.exists():
        raise FileNotFoundError(
            f"Raw data directory not found: {RAW_DIR}"
        )

    json_files = sorted({
        file_path
        for pattern in RAW_PATTERNS
        for file_path in RAW_DIR.glob(pattern)
    })

    if not json_files:
        raise FileNotFoundError(
            "No Sensor.Community V1/V2 JSON files found."
        )

    total_records = 0
    malformed_files = 0
    malformed_records = 0
    invalid_measurements = 0

    measurement_types = Counter()
    missing_values = Counter()
    sensor_types = Counter()

    for file_path in json_files:

        print(f"\nReading: {file_path.name}")

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                records = json.load(file)

        except (json.JSONDecodeError, OSError, UnicodeError) as error:
            print(f"Skipped: Unable to read JSON file ({error})")
            malformed_files += 1
            continue

        if not isinstance(records, list):
            print("Skipped: Unexpected JSON format.")
            malformed_files += 1
            continue

        print(f"Records: {len(records)}")
        total_records += len(records)

        for record in records:

            if not isinstance(record, dict):
                malformed_records += 1
                continue

            for field in [
                "id",
                "timestamp",
                "location",
                "sensor",
                "sensordatavalues",
            ]:
                if field not in record or record[field] is None:
                    missing_values[field] += 1

            sensor = record.get("sensor")

            if not isinstance(sensor, dict):
                sensor_types["Unknown"] += 1
            else:
                sensor_info = sensor.get("sensor_type")

                if isinstance(sensor_info, dict):
                    sensor_name = sensor_info.get("name") or "Unknown"
                else:
                    sensor_name = "Unknown"

                sensor_types[str(sensor_name)] += 1

            measurements = record.get("sensordatavalues")

            if not isinstance(measurements, list):
                if measurements is not None:
                    missing_values["invalid_measurements_structure"] += 1
                continue

            for measurement in measurements:

                if not isinstance(measurement, dict):
                    invalid_measurements += 1
                    continue

                value_type = measurement.get("value_type") or "Unknown"
                measurement_types[str(value_type)] += 1

                if measurement.get("value") is None:
                    missing_values["measurement_value"] += 1

    print("\n" + "=" * 50)
    print("INSPECTION SUMMARY")
    print("=" * 50)

    print(f"JSON files found: {len(json_files)}")
    print(f"Malformed files skipped: {malformed_files}")
    print(f"Total records: {total_records}")
    print(f"Malformed records skipped: {malformed_records}")
    print(f"Invalid measurement entries: {invalid_measurements}")

    print("\nSensor types:")
    for name, count in sensor_types.most_common():
        print(f"{name}: {count}")

    print("\nMeasurement types:")
    for name, count in measurement_types.most_common():
        print(f"{name}: {count}")

    print("\nMissing values:")
    for name, count in missing_values.items():
        print(f"{name}: {count}")

    print("\nRaw data inspection completed.")


if __name__ == "__main__":
    inspect_raw_data()
