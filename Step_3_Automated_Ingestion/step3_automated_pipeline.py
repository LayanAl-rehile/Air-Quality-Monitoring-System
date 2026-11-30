# STEP 3 - Automated Data Ingestion Pipeline
# Runs data collection and PostgreSQL ingestion every hour.

import argparse
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STEP3_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ingest_sensor_data import SOURCES, ingest_source

INTERVAL_SECONDS = 3600


def run_script(filename, arguments=None):
    command = [
        sys.executable,
        str(STEP3_DIR / filename),
        *(arguments or []),
    ]

    subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=True,
    )


def run_pipeline(test_mode=False):

    print("\nSTEP 3 - Automated Ingestion Pipeline", flush=True)
    print("Started:", datetime.now(timezone.utc).isoformat())

    # 1. Ensure all required sources exist before ingestion.
    run_script("step3_register_sources.py")

    # 2. Collect fresh V1 and V2 raw data.
    if not test_mode:
        for name, url in SOURCES.items():
            if not ingest_source(name, url):
                raise RuntimeError(
                    f"Raw data collection failed: {name}"
                )

    # 3. Insert sensor readings into PostgreSQL.
    sensor_arguments = ["--limit", "20"] if test_mode else []

    run_script(
        "step3_ingest_sensor_community.py",
        sensor_arguments,
    )

    # 4. Collect and insert Open-Meteo weather data.
    run_script("step3_ingest_open_meteo.py")

    print("\nSTEP 3 - Pipeline cycle completed.", flush=True)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--test",
        action="store_true",
        help="Test with existing raw data and 20 records per source",
    )

    parser.add_argument(
        "--hourly",
        action="store_true",
        help="Repeat the pipeline every hour",
    )

    args = parser.parse_args()

    if args.test and args.hourly:
        parser.error("--test and --hourly cannot be combined")

    # Validate all required connection settings before starting a cycle.
    from db_config import get_db_config
    get_db_config()

    while True:

        cycle_start = time.monotonic()

        try:
            run_pipeline(test_mode=args.test)

        except Exception as error:
            print(f"Pipeline cycle failed: {error}", flush=True)

            if not args.hourly:
                raise

        if not args.hourly:
            break

        elapsed = time.monotonic() - cycle_start
        remaining = max(0, INTERVAL_SECONDS - elapsed)

        print("Next cycle scheduled after:", round(remaining), "seconds")
        time.sleep(remaining)


if __name__ == "__main__":
    main()