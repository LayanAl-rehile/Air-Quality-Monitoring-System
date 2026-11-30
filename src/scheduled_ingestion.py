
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

INTERVAL_SECONDS = 3600

print("AIR QUALITY INTEGRATED PIPELINE", flush=True)
print("Collection and database ingestion interval: 1 hour", flush=True)

while True:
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

        print("\nIntegrated pipeline completed successfully.", flush=True)

    except subprocess.CalledProcessError as error:
        print(
            f"\nPipeline failed with exit code: {error.returncode}",
            flush=True
        )

    except Exception as error:
        print(f"\nPipeline error: {error}", flush=True)

    print("\nWaiting 1 hour for the next cycle...", flush=True)
    time.sleep(INTERVAL_SECONDS)
