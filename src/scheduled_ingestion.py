import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PIPELINE_SCRIPT = (
    PROJECT_ROOT
    / "Step_3_Automated_Ingestion"
    / "step3_automated_pipeline.py"
)

INTERVAL_SECONDS = int(
    os.getenv("AIR_QUALITY_INTERVAL_SECONDS", "3600")
)

if INTERVAL_SECONDS <= 0:
    raise ValueError(
        "AIR_QUALITY_INTERVAL_SECONDS must be greater than zero."
    )

print("AIR QUALITY INTEGRATED PIPELINE", flush=True)

print(
    f"Collection and database ingestion interval: "
    f"{INTERVAL_SECONDS} seconds "
    f"({INTERVAL_SECONDS / 60:g} minutes)",
    flush=True
)

while True:

    cycle_start = time.monotonic()

    print(
        f"\nPipeline cycle started: "
        f"{datetime.now(timezone.utc).isoformat()}",
        flush=True
    )

    try:
        subprocess.run(
            [sys.executable, str(PIPELINE_SCRIPT)],
            cwd=PROJECT_ROOT,
            check=True
        )

        print(
            "\nIntegrated pipeline completed successfully.",
            flush=True
        )

    except subprocess.CalledProcessError as error:
        print(
            f"\nPipeline failed with exit code: {error.returncode}",
            flush=True
        )

    except Exception as error:
        print(
            f"\nPipeline error: {error}",
            flush=True
        )

    elapsed_seconds = time.monotonic() - cycle_start

    remaining_seconds = max(
        0,
        INTERVAL_SECONDS - elapsed_seconds
    )

    print(
        f"\nCycle duration: {elapsed_seconds:.2f} seconds.",
        flush=True
    )

    print(
        f"Waiting {remaining_seconds:.2f} seconds "
        f"for the next cycle...",
        flush=True
    )

    time.sleep(remaining_seconds)