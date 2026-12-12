
import json
from pathlib import Path
from collections import defaultdict

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"

files = sorted(RAW_DIR.glob("sensor_community_v2_*.json"))

if not files:
    print("No V2 JSON files found.")
    raise SystemExit

records_by_id = defaultdict(list)

# Read all V2 files
for file_path in files:
    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    for record in data:
        record_id = record.get("id")

        if record_id is not None:
            records_by_id[record_id].append(record)

# Find duplicated IDs
duplicates = {
    record_id: records
    for record_id, records in records_by_id.items()
    if len(records) > 1
}

identical_groups = 0
different_groups = 0

print("=" * 50)
print("V2 DUPLICATE RECORD ID INSPECTION")
print("=" * 50)

print(f"Files inspected: {len(files)}")
print(f"Duplicate ID groups: {len(duplicates)}")

for record_id, records in duplicates.items():

    # Compare complete record contents
    normalized_records = [
        json.dumps(record, sort_keys=True, ensure_ascii=False)
        for record in records
    ]

    if len(set(normalized_records)) == 1:
        identical_groups += 1
        status = "IDENTICAL"
    else:
        different_groups += 1
        status = "DIFFERENT"

    print(f"\nRecord ID: {record_id}")
    print(f"Number of occurrences: {len(records)}")
    print(f"Content status: {status}")

    if status == "DIFFERENT":
        for index, record in enumerate(records, start=1):
            print(f"\nOccurrence {index}:")
            print(json.dumps(record, indent=2, ensure_ascii=False))

print("\n" + "=" * 50)
print("SUMMARY")
print("=" * 50)
print(f"Identical duplicate groups: {identical_groups}")
print(f"Different duplicate groups: {different_groups}")
print("Inspection completed.")
