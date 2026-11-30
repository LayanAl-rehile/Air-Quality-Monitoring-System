
import json
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def inspect_file(file_path):
    print("\n" + "=" * 60)
    print(f"FILE: {file_path.name}")
    print("=" * 60)

    with open(file_path, "r", encoding="utf-8") as file:
        records = json.load(file)

    print(f"Total records: {len(records)}")

    if not records:
        print("File is empty.")
        return

    # Inspect top-level fields
    top_fields = Counter()
    measurement_types = Counter()
    sensor_types = Counter()
    missing_fields = Counter()

    for record in records:
        top_fields.update(record.keys())

        location = record.get("location") or {}
        sensor = record.get("sensor") or {}

        sensor_type = (
            sensor.get("sensor_type", {}).get("name")
            if isinstance(sensor.get("sensor_type"), dict)
            else None
        )

        if sensor_type:
            sensor_types[sensor_type] += 1

        if not record.get("timestamp"):
            missing_fields["timestamp"] += 1

        if not location.get("latitude"):
            missing_fields["latitude"] += 1

        if not location.get("longitude"):
            missing_fields["longitude"] += 1

        if not sensor.get("id"):
            missing_fields["sensor_id"] += 1

        values = record.get("sensordatavalues") or []

        for item in values:
            measurement_types[item.get("value_type", "Unknown")] += 1

    print("\nTop-level fields:")
    for field, count in top_fields.most_common():
        print(f"  {field}: {count}")

    print("\nMeasurement types:")
    for name, count in measurement_types.most_common():
        print(f"  {name}: {count}")

    print("\nSensor types:")
    for name, count in sensor_types.most_common(15):
        print(f"  {name}: {count}")

    print("\nMissing values:")
    for field, count in missing_fields.items():
        print(f"  {field}: {count}")

    print("\nFirst record example:")
    print(json.dumps(records[0], indent=2, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    files = sorted(RAW_DIR.glob("*.json"))

    if not files:
        print("No JSON files found in data/raw.")
    else:
        print(f"Found {len(files)} raw JSON files.")

        for file_path in files:
            inspect_file(file_path)

    print("\nRaw data inspection completed.")
