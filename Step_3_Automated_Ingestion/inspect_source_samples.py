# STEP 3 - Inspect Raw API Data
# Purpose: Examine V1 and V2 records before database ingestion.

import json
from pathlib import Path
from pprint import pprint

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

for version in ["v1", "v2"]:

    files = sorted(
        RAW_DIR.glob(f"sensor_community_{version}_*.json")
    )

    if not files:
        print(f"No raw files found for {version}")
        continue

    latest_file = files[-1]

    with open(latest_file, "r", encoding="utf-8") as file:
        records = json.load(file)

    print("\n" + "=" * 50)
    print(f"STEP 3 - SENSOR.COMMUNITY {version.upper()}")
    print("=" * 50)

    print(f"File: {latest_file.name}")
    print(f"Total records: {len(records)}")

    if records:
        print("\nSample record:")
        pprint(records[0], sort_dicts=False)

print("\nSTEP 3 - Inspection completed.")
