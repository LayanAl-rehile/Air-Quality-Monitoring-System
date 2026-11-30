
import json
from pathlib import Path
from collections import Counter

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_value(value):
    try:
        return round(float(value), 6)
    except (ValueError, TypeError):
        return str(value).strip()


def inspect_source(version):
    files = sorted(RAW_DIR.glob(f"sensor_community_{version}_*.json"))

    if not files:
        print(f"\nNo files found for {version.upper()}.")
        return set()

    observations = []
    record_ids = []

    for file_path in files:
        data = load_json(file_path)

        if not isinstance(data, list):
            print(f"Unexpected JSON format in {file_path.name}")
            continue

        for record in data:
            record_ids.append(record.get("id"))

            sensor = record.get("sensor") or {}
            sensor_id = sensor.get("id")
            timestamp = record.get("timestamp")

            for measurement in record.get("sensordatavalues") or []:
                measurement_type = measurement.get("value_type")
                value = normalize_value(measurement.get("value"))

                if sensor_id is None or timestamp is None:
                    continue

                observations.append({
                    "record_id": record.get("id"),
                    "sensor_id": sensor_id,
                    "timestamp": timestamp,
                    "type": measurement_type,
                    "value": value
                })

    # Duplicate record IDs
    valid_ids = [item for item in record_ids if item is not None]
    id_counts = Counter(valid_ids)
    duplicate_ids = sum(count - 1 for count in id_counts.values() if count > 1)

    # Repeated measurements from the same sensor
    logical_keys = [
        (item["sensor_id"], item["timestamp"], item["type"])
        for item in observations
    ]
    logical_counts = Counter(logical_keys)
    duplicate_measurements = sum(
        count - 1 for count in logical_counts.values() if count > 1
    )

    # Store complete observations for V1/V2 comparison
    observation_keys = {
        (
            item["sensor_id"],
            item["timestamp"],
            item["type"],
            item["value"]
        )
        for item in observations
    }

    print(f"\n{'=' * 45}")
    print(f"{version.upper()} DUPLICATE CHECK")
    print(f"{'=' * 45}")
    print(f"Files inspected: {len(files)}")
    print(f"Records: {len(record_ids)}")
    print(f"Measurements: {len(observations)}")
    print(f"Duplicate record IDs: {duplicate_ids}")
    print(f"Repeated sensor measurements: {duplicate_measurements}")

    return observation_keys


v1_observations = inspect_source("v1")
v2_observations = inspect_source("v2")

# Compare observations shared between V1 and V2
shared_observations = v1_observations.intersection(v2_observations)

print(f"\n{'=' * 45}")
print("V1 AND V2 COMPARISON")
print(f"{'=' * 45}")
print(f"Identical observations in both sources: {len(shared_observations)}")
print("\nDuplicate inspection completed.")
