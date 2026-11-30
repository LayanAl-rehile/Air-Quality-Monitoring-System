# STEP 3 - Duplicate Record Audit
# Check whether repeated IDs contain complementary or conflicting data.

import json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

groups = defaultdict(list)

for file_path in sorted(RAW_DIR.glob("sensor_community_v2_*.json")):
    with open(file_path, encoding="utf-8") as file:
        records = json.load(file)

    for record in records:
        record_id = record.get("id")
        if record_id is not None:
            groups[record_id].append(record)

complementary = 0
repeated = 0
conflicting = 0
duplicate_groups = 0

for record_id, records in groups.items():

    if len(records) < 2:
        continue

    duplicate_groups += 1

    identities = {
        (
            r.get("timestamp"),
            r.get("sensor", {}).get("id"),
            r.get("location", {}).get("id"),
        )
        for r in records
    }

    measurements = defaultdict(set)

    for record in records:
        for item in record.get("sensordatavalues", []):
            measurement_type = item.get("value_type")
            measurement_value = item.get("value")

            measurements[measurement_type].add(
                str(measurement_value)
            )

    has_conflict = (
        len(identities) > 1
        or any(len(values) > 1 for values in measurements.values())
    )

    if has_conflict:
        conflicting += 1

    elif len(measurements) > 1:
        complementary += 1

    else:
        repeated += 1

print("\nSTEP 3 - V2 DUPLICATE AUDIT")
print("=" * 45)
print(f"Duplicate ID groups: {duplicate_groups}")
print(f"Complementary groups: {complementary}")
print(f"Repeated single-type groups: {repeated}")
print(f"Conflicting groups: {conflicting}")
print("=" * 45)
print("STEP 3 - Audit completed.")
