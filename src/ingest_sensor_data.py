import requests
import json
import sys
import time

from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

MAX_ATTEMPTS = 4

RETRYABLE_STATUS_CODES = {
    429, 500, 502, 503, 504
}


def get_retry_delay(attempt, response=None):

    delay = 2 ** attempt

    if response is not None:

        retry_after = response.headers.get("Retry-After")

        if retry_after:

            try:
                server_delay = int(retry_after)

                delay = max(delay, server_delay)

            except (ValueError, TypeError):

                try:
                    retry_time = parsedate_to_datetime(retry_after)

                    if retry_time.tzinfo is None:
                        retry_time = retry_time.replace(
                            tzinfo=timezone.utc
                        )

                    server_delay = (
                        retry_time - datetime.now(timezone.utc)
                    ).total_seconds()

                    delay = max(delay, server_delay)

                except (ValueError, TypeError, OverflowError):
                    pass

    return delay


def ingest_source(name, url):

    print(f"\nCollecting Sensor.Community {name} data...")

    data = None

    for attempt in range(1, MAX_ATTEMPTS + 1):

        response = None

        print(
            f"Download attempt {attempt}/{MAX_ATTEMPTS} "
            f"for {name}...",
            flush=True
        )

        try:

            with requests.Session() as session:

                response = session.get(
                    url,
                    timeout=60,
                    headers={
                        "User-Agent": "AirQualityMonitoringProject/1.0"
                    }
                )

                response.raise_for_status()

                candidate = response.json()

            if not isinstance(candidate, list):
                raise ValueError("Unexpected API response format")

            data = candidate

            break

        except requests.exceptions.HTTPError as error:

            status_code = (
                error.response.status_code
                if error.response is not None
                else None
            )

            print(
                f"HTTP error for {name}: {error}",
                flush=True
            )

            if status_code not in RETRYABLE_STATUS_CODES:
                return False

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ContentDecodingError,
            requests.exceptions.JSONDecodeError,
        ) as error:

            print(
                f"Retryable download error for {name}: {error}",
                flush=True
            )

        except requests.RequestException as error:

            print(
                f"Connection error for {name}: {error}",
                flush=True
            )

            return False

        except ValueError as error:

            print(
                f"Invalid API response for {name}: {error}",
                flush=True
            )

        if attempt == MAX_ATTEMPTS:

            print(
                f"Collection failed for {name} "
                f"after {MAX_ATTEMPTS} attempts.",
                flush=True
            )

            return False

        delay = get_retry_delay(attempt, response)

        print(
            f"Retrying {name} in {delay:g} seconds...",
            flush=True
        )

        time.sleep(delay)

    if data is None:
        return False

    timestamp = datetime.now(timezone.utc)

    filename = (
        f"sensor_community_{name.lower()}_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    )

    file_path = RAW_DIR / filename

    temp_path = file_path.with_suffix(".json.partial")

    try:

        with open(temp_path, "w", encoding="utf-8") as file:

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=2
            )

        # Publish only after the JSON file is fully written.
        temp_path.replace(file_path)

    except (OSError, ValueError) as error:

        print(
            f"Processing or saving error for {name}: {error}",
            flush=True
        )

        try:
            temp_path.unlink(missing_ok=True)

        except OSError as cleanup_error:

            print(
                f"Temporary file cleanup error: {cleanup_error}",
                flush=True
            )

        return False

    print("Collection successful!")
    print(f"Source: {name}")
    print(f"Records collected: {len(data)}")
    print(f"Saved file: {file_path}")

    return True


if __name__ == "__main__":

    print("AIR QUALITY DATA INGESTION")
    print("=" * 40)

    results = {
        name: ingest_source(name, url)
        for name, url in SOURCES.items()
    }

    failed_sources = [
        name
        for name, succeeded in results.items()
        if not succeeded
    ]

    if failed_sources:

        print(
            "\nData ingestion completed with failures: "
            + ", ".join(failed_sources)
        )

        sys.exit(1)

    print(
        "\nData ingestion process completed "
        "successfully for all sources."
    )