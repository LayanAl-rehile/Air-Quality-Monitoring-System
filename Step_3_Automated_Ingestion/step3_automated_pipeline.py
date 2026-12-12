
# STEP 3 - Automated Data Ingestion Pipeline
# Runs data collection and PostgreSQL ingestion every hour by default.

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STEP3_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ingest_sensor_data import SOURCES, ingest_source


INTERVAL_SECONDS = int(
    os.getenv("AIR_QUALITY_INTERVAL_SECONDS", "3600")
)


def run_script(filename, arguments=None):
    """
    Execute a Step 3 script using the current Python interpreter.
    Stop the current pipeline cycle if the script fails.
    """

    command = [
        sys.executable,
        str(STEP3_DIR / filename),
        *(arguments or []),
    ]

    print(
        f"\nRunning: {filename}",
        flush=True,
    )

    subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=True,
    )


def run_pipeline(test_mode=False):

    print(
        "\nSTEP 3 - Automated Ingestion Pipeline",
        flush=True,
    )

    print(
        "Started:",
        datetime.now(timezone.utc).isoformat(),
        flush=True,
    )

    # 1. Ensure all required sources exist before ingestion.
    run_script("step3_register_sources.py")

    # 2. Collect fresh V1 and V2 raw sensor data.
    if not test_mode:

        for name, url in SOURCES.items():

            print(
                f"\nCollecting sensor source: {name}",
                flush=True,
            )

            if not ingest_source(name, url):

                raise RuntimeError(
                    f"Raw data collection failed: {name}"
                )

    else:

        print(
            "\nTEST MODE: Using existing raw sensor data.",
            flush=True,
        )

    # 3. Insert Sensor.Community readings into PostgreSQL.
    sensor_arguments = (
        ["--limit", "20"]
        if test_mode
        else []
    )

    run_script(
        "step3_ingest_sensor_community.py",
        sensor_arguments,
    )

    # 4. Collect and insert reference-point forecast weather.
    run_script(
        "step3_ingest_open_meteo.py"
    )

    # 5. Collect and insert historical weather for sensor locations.
    #
    # Normal mode:
    # Update the latest completed UTC day.
    # Existing complete location-day coverage is skipped.
    #
    # Test mode:
    # Perform an API smoke test for up to two coordinate groups.
    # No historical weather records are inserted in test mode.

    if test_mode:

        historical_weather_arguments = [
            "--dry-run",
            "--recent-days",
            "1",
            "--limit-locations",
            "2",
        ]

    else:

        historical_weather_arguments = [
            "--recent-days",
            "1",
        ]

    run_script(
        "step3_ingest_historical_weather_by_location.py",
        historical_weather_arguments,
    )

    print(
        "\nSTEP 3 - Pipeline cycle completed.",
        flush=True,
    )


def main():

    parser = argparse.ArgumentParser(
        description="Automated air quality and weather ingestion pipeline."
    )

    parser.add_argument(
        "--test",
        action="store_true",
        help="Test using existing raw sensor data and limited records.",
    )

    parser.add_argument(
        "--hourly",
        action="store_true",
        help=(
            "Repeat the pipeline using AIR_QUALITY_INTERVAL_SECONDS "
            "(3600 seconds by default)."
        ),
    )

    args = parser.parse_args()

    if args.test and args.hourly:

        parser.error(
            "--test and --hourly cannot be combined"
        )

    # Validate database connection settings before starting.
    from db_config import get_db_config

    get_db_config()

    while True:

        cycle_start = time.monotonic()

        try:

            run_pipeline(
                test_mode=args.test
            )

        except Exception as error:

            print(
                f"\nPipeline cycle failed: {error}",
                flush=True,
            )

            if not args.hourly:
                raise

        if not args.hourly:
            break

        elapsed = time.monotonic() - cycle_start

        remaining = max(
            0,
            INTERVAL_SECONDS - elapsed,
        )

        print(
            f"\nNext cycle scheduled in {round(remaining)} seconds "
            f"({INTERVAL_SECONDS} seconds interval).",
            flush=True,
        )

        time.sleep(remaining)


if __name__ == "__main__":
    main()
