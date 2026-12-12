# STEP 3 - Compare Duplicate V2 Records
# Purpose: Identify differences before database ingestion.

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

files = sorted(RAW_DIR.glob("sensor_community_v2_*.json"))

seen = {}


def get_measurements(record):
    return {
        item.get("value_type"): item.get("value")
        for item in record.get("sensordatavalues", [])
    }


for file_path in files:

    with open(file_path, "r", encoding="utf-8") as file:
        records = json.load(file)

    for record in records:

        record_id = record.get("id")

        if record_id is None:
            continue

        if record_id in seen:

            old_file, old_record = seen[record_id]

            if old_record != record:

                print("\nSTEP 3 - V2 DUPLICATE COMPARISON")
                print("=" * 45)

                print(f"Record ID: {record_id}")
                print(f"First file: {old_file}")
                print(f"Second file: {file_path.name}")

                print("\nFIRST RECORD")
                print("Timestamp:", old_record.get("timestamp"))
                print("Sensor ID:", old_record.get("sensor", {}).get("id"))
                print("Location ID:", old_record.get("location", {}).get("id"))
                print("Measurements:", get_measurements(old_record))

                print("\nSECOND RECORD")
                print("Timestamp:", record.get("timestamp"))
                print("Sensor ID:", record.get("sensor", {}).get("id"))
                print("Location ID:", record.get("location", {}).get("id"))
                print("Measurements:", get_measurements(record))

                changed = [
                    key for key in set(old_record) | set(record)
                    if old_record.get(key) != record.get(key)
                ]

                print("\nChanged fields:", sorted(changed))
                print("\nSTEP 3 - Comparison completed.")

                raise SystemExit(0)

        else:
            seen[record_id] = (file_path.name, record)

print("No different duplicate records found.")
