# STEP 4 - Raw Data Inspection
# Purpose: Analyze collected Sensor.Community JSON data
# before applying data cleaning and transformation.

import json
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def inspect_raw_data():

    print("STEP 4 - Raw Data Inspection")
    print("=" * 50)

    if not RAW_DIR.exists():
        raise FileNotFoundError(
            f"Raw data directory not found: {RAW_DIR}"
        )

    json_files = list(RAW_DIR.glob("*.json"))

    if not json_files:
        raise FileNotFoundError("No JSON files found.")

    total_records = 0
    measurement_types = Counter()
    missing_values = Counter()
    sensor_types = Counter()

    for file_path in json_files:

        print(f"\nReading: {file_path.name}")

        with open(file_path, "r", encoding="utf-8") as file:
            records = json.load(file)

        if not isinstance(records, list):
            print("Skipped: Unexpected JSON format.")
            continue

        print(f"Records: {len(records)}")
        total_records += len(records)

        for record in records:

            for field in ["id", "timestamp", "location",
                          "sensor", "sensordatavalues"]:

                if record.get(field) is None:
                    missing_values[field] += 1

            sensor = record.get("sensor") or {}
            sensor_info = sensor.get("sensor_type") or {}

            sensor_name = sensor_info.get("name", "Unknown")
            sensor_types[sensor_name] += 1

            measurements = record.get("sensordatavalues") or []

            for measurement in measurements:

                value_type = measurement.get("value_type", "Unknown")
                measurement_types[value_type] += 1

                if measurement.get("value") is None:
                    missing_values["measurement_value"] += 1

    print("\n" + "=" * 50)
    print("INSPECTION SUMMARY")
    print("=" * 50)

    print(f"JSON files found: {len(json_files)}")
    print(f"Total records: {total_records}")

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