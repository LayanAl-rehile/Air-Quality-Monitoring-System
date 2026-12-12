"""
Step 3 - Location-specific historical weather ingestion.

Fetches hourly Open-Meteo Historical Forecast data for the actual locations
associated with German sensor observations, then stores it in the existing
weather_observations table.

This script is additive:
- It does not modify the existing forecast-weather ingestion script.
- It does not alter the database schema.
- It uses a separate data_sources row to distinguish historical model data
  from the existing single-reference-point forecast data.
- It preserves each API response under data/raw/open_meteo_historical/.

Run a small API-only smoke test first:
    python step3_ingest_historical_weather_by_location.py --dry-run --limit-locations 10

Then run ingestion in batches; completed coordinate groups are skipped:
    python step3_ingest_historical_weather_by_location.py
"""

import argparse
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg
import requests
from requests.adapters import HTTPAdapter
from open_meteo_rate_limit import budgeted_get, estimate_cost

from db_config import get_db_config


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "open_meteo_historical"

# Open-Meteo Historical Forecast API. DWD ICON-D2 provides a high-resolution
# model over Central Europe; the API documents approximately 2 km resolution.
API_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
MODEL = "icon_d2"

VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "surface_pressure",
)

# Broad Germany screening bounds, not an official administrative boundary.
# country_code='DE' remains required as the project's source-scope condition.
LAT_MIN, LAT_MAX = 47.0, 56.0
LON_MIN, LON_MAX = 5.0, 16.0

BATCH_SIZE = 25
SOURCE_NAME = "Open-Meteo Historical Weather"
SOURCE_VERSION = "HISTORICAL_ICON_D2"


def build_session():
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=0))
    session.headers.update(
        {"User-Agent": "AirQualityMonitoringProject/1.0"}
    )
    return session


def get_location_groups(
    cursor,
    source_id,
    expected_hours,
    start_date=None,
    end_date=None,
):
    """Return coordinate groups with incomplete coverage in a date window.

    When start_date/end_date are omitted, preserve the original full-history
    coverage check. When supplied, count only records in that inclusive window.
    """
    date_filter = ""
    parameters = [LAT_MIN, LAT_MAX, LON_MIN, LON_MAX, source_id]

    if (start_date is None) != (end_date is None):
        raise ValueError("start_date and end_date must be supplied together.")

    if start_date is not None:
        date_filter = """
             AND w.observed_at >= %s::date
             AND w.observed_at < (%s::date + INTERVAL '1 day')
        """
        parameters.extend([start_date, end_date])

    parameters.append(expected_hours)

    cursor.execute(
        f"""
        WITH eligible_locations AS (
            SELECT
                l.location_id,
                l.latitude::double precision AS latitude,
                l.longitude::double precision AS longitude
            FROM locations AS l
            WHERE l.country_code = 'DE'
              AND l.latitude BETWEEN %s AND %s
              AND l.longitude BETWEEN %s AND %s
              AND NOT (l.latitude = 0 AND l.longitude = 0)
              AND EXISTS (
                  SELECT 1
                  FROM observations AS o
                  WHERE o.location_id = l.location_id
              )
        ),
        location_coverage AS (
            SELECT
                el.location_id,
                el.latitude,
                el.longitude,
                COUNT(DISTINCT w.observed_at) AS covered_hours
            FROM eligible_locations AS el
            LEFT JOIN weather_observations AS w
              ON w.location_id = el.location_id
             AND w.source_id = %s
             {date_filter}
            GROUP BY el.location_id, el.latitude, el.longitude
        )
        SELECT
            latitude,
            longitude,
            array_agg(location_id ORDER BY location_id) AS location_ids
        FROM location_coverage
        GROUP BY latitude, longitude
        HAVING BOOL_OR(covered_hours < %s)
        ORDER BY latitude, longitude
        """,
        tuple(parameters),
    )
    return [
        {
            "latitude": float(row[0]),
            "longitude": float(row[1]),
            "location_ids": list(row[2]),
        }
        for row in cursor.fetchall()
    ]


def get_observation_date_range(cursor):
    cursor.execute(
        """
        SELECT
            MIN(o.observed_at)::date,
            MAX(o.observed_at)::date
        FROM observations AS o
        JOIN locations AS l ON l.location_id = o.location_id
        WHERE l.country_code = 'DE'
          AND l.latitude BETWEEN %s AND %s
          AND l.longitude BETWEEN %s AND %s
          AND NOT (l.latitude = 0 AND l.longitude = 0)
        """,
        (LAT_MIN, LAT_MAX, LON_MIN, LON_MAX),
    )
    start_date, end_date = cursor.fetchone()
    if start_date is None or end_date is None:
        raise RuntimeError(
            "No eligible German observation dates were found."
        )
    return start_date.isoformat(), end_date.isoformat()



def get_recent_date_range(max_observation_date, recent_days):
    """Return a complete UTC-day lookback window ending no later than yesterday.

    The current UTC day is intentionally excluded because its hourly data is
    incomplete and would otherwise be repeatedly re-fetched every cycle.
    """
    if recent_days < 1:
        raise ValueError("recent_days must be at least 1.")

    if isinstance(max_observation_date, str):
        max_observation_date = date.fromisoformat(max_observation_date)

    yesterday_utc = datetime.now(timezone.utc).date() - timedelta(days=1)
    end_day = min(max_observation_date, yesterday_utc)
    start_day = end_day - timedelta(days=recent_days - 1)

    if start_day > end_day:
        raise RuntimeError("No completed UTC observation days are available.")

    return start_day.isoformat(), end_day.isoformat()


def ensure_weather_source(cursor):
    cursor.execute(
        """
        INSERT INTO data_sources (source_name, api_version)
        VALUES (%s, %s)
        ON CONFLICT (source_name)
        DO UPDATE SET api_version = EXCLUDED.api_version
        RETURNING source_id
        """,
        (SOURCE_NAME, SOURCE_VERSION),
    )
    return cursor.fetchone()[0]


def finite_or_none(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def normalize_response(payload, expected_count):
    # Open-Meteo returns a list of response objects for multiple coordinates.
    if isinstance(payload, dict):
        responses = [payload]
    elif isinstance(payload, list):
        responses = payload
    else:
        raise ValueError("Unexpected Open-Meteo response structure.")

    if len(responses) != expected_count:
        raise ValueError(
            f"Expected {expected_count} location responses, "
            f"received {len(responses)}."
        )

    return responses


def rows_for_location(response, location_ids):
    hourly = response.get("hourly")
    if not isinstance(hourly, dict):
        raise ValueError("Open-Meteo response is missing the hourly object.")

    timestamps = hourly.get("time")
    if not isinstance(timestamps, list):
        raise ValueError("Open-Meteo hourly time array is missing.")

    for variable in VARIABLES:
        values = hourly.get(variable)
        if not isinstance(values, list) or len(values) != len(timestamps):
            raise ValueError(
                f"Unexpected hourly array length for {variable}."
            )

    rows = []
    for index, timestamp_text in enumerate(timestamps):
        observed_at = datetime.fromisoformat(
            str(timestamp_text).replace("Z", "+00:00")
        )
        if observed_at.tzinfo is not None:
            observed_at = observed_at.astimezone(timezone.utc).replace(
                tzinfo=None
            )

        values = [
            finite_or_none(hourly[variable][index])
            for variable in VARIABLES
        ]

        for location_id in location_ids:
            rows.append(
                (
                    location_id,
                    observed_at,
                    values[0],
                    values[1],
                    values[2],
                    values[3],
                )
            )
    return rows


def save_raw_response(batch_number, start_date, end_date, coordinates, payload):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    collected_at = datetime.now(timezone.utc)
    filename = (
        f"open_meteo_historical_{collected_at.strftime('%Y%m%d_%H%M%S_%f')}"
        f"_batch{batch_number:04d}.json"
    )
    path = RAW_DIR / filename

    wrapper = {
        "request_metadata": {
            "endpoint": API_URL,
            "model": MODEL,
            "start_date": start_date,
            "end_date": end_date,
            "timezone": "UTC",
            "hourly_variables": list(VARIABLES),
            "coordinates": coordinates,
            "collected_at_utc": collected_at.isoformat(),
        },
        "response": payload,
    }
    with path.open("w", encoding="utf-8") as output:
        json.dump(wrapper, output, ensure_ascii=False, indent=2)
    return path


def fetch_batch(session, batch, start_date, end_date):
    params = {
        "latitude": ",".join(f"{item['latitude']:.6f}" for item in batch),
        "longitude": ",".join(f"{item['longitude']:.6f}" for item in batch),
        "hourly": ",".join(VARIABLES),
        "start_date": start_date,
        "end_date": end_date,
        "timezone": "UTC",
        "models": MODEL,
    }
    days = (date.fromisoformat(end_date) - date.fromisoformat(start_date)).days + 1
    response = budgeted_get(
        session, API_URL, cost=estimate_cost(len(batch), days),
        params=params, timeout=(15, 90), retries=4,
    )
    response.raise_for_status()
    return response.json()


def ingest(
    dry_run=False,
    limit_locations=None,
    batch_size=BATCH_SIZE,
    recent_days=None,
):
    print("STEP 3 - Location-specific historical weather ingestion")
    print("=" * 65)
    print(f"API model: {MODEL}")
    print(f"API endpoint: {API_URL}")
    print(f"Batch size: {batch_size}")
    print(f"Dry run: {dry_run}")
    print(
        "Mode: " + (
            f"recent window ({recent_days} complete UTC days)"
            if recent_days is not None
            else "full historical backfill"
        )
    )

    total_prepared_rows = 0
    total_affected_rows = 0
    total_batches = 0

    with psycopg.connect(**get_db_config(), connect_timeout=10) as connection:
        with connection.cursor() as cursor:
            observation_start, observation_end = get_observation_date_range(cursor)

            if recent_days is None:
                start_date = observation_start
                end_date = observation_end
                start_day = date.fromisoformat(start_date)
                end_day = date.fromisoformat(end_date)
            else:
                start_date, end_date = get_recent_date_range(
                    date.fromisoformat(observation_end), recent_days
                )
                start_day = date.fromisoformat(start_date)
                end_day = date.fromisoformat(end_date)

            expected_hours = ((end_day - start_day).days + 1) * 24

            if dry_run:
                cursor.execute(
                    "SELECT source_id FROM data_sources WHERE source_name = %s",
                    (SOURCE_NAME,),
                )
                source_row = cursor.fetchone()
                source_id = source_row[0] if source_row else -1
            else:
                source_id = ensure_weather_source(cursor)
                connection.commit()

            locations = get_location_groups(
                cursor,
                source_id,
                expected_hours,
                start_date=start_date if recent_days is not None else None,
                end_date=end_date if recent_days is not None else None,
            )

            print(f"Sensor observation date range: {observation_start} to {observation_end}")
            print(f"Weather request date range: {start_date} to {end_date}")
            print(f"Expected hourly records per location in window: {expected_hours}")
            print(f"Incomplete coordinate groups remaining: {len(locations)}")

            if limit_locations is not None:
                locations = locations[:limit_locations]
                print(f"Coordinate groups selected by limit: {len(locations)}")

            if not locations:
                print("All eligible coordinate groups have complete coverage in the selected window.")
                print("No API requests or database changes were necessary.")
                return

            session = build_session()
            try:
                for offset in range(0, len(locations), batch_size):
                    batch = locations[offset:offset + batch_size]
                    batch_number = total_batches + 1

                    payload = fetch_batch(session, batch, start_date, end_date)
                    responses = normalize_response(payload, len(batch))

                    coordinates = [
                        {
                            "latitude": item["latitude"],
                            "longitude": item["longitude"],
                            "location_ids": item["location_ids"],
                        }
                        for item in batch
                    ]
                    raw_path = save_raw_response(
                        batch_number, start_date, end_date, coordinates, payload
                    )

                    batch_rows = []
                    for item, weather_response in zip(batch, responses):
                        batch_rows.extend(
                            rows_for_location(
                                weather_response, item["location_ids"]
                            )
                        )

                    affected_rows = 0
                    if not dry_run and batch_rows:
                        cursor.executemany(
                            """
                            INSERT INTO weather_observations
                                (
                                    location_id, source_id, observed_at,
                                    temperature_2m, relative_humidity_2m,
                                    wind_speed_10m, surface_pressure
                                )
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (location_id, source_id, observed_at)
                            DO UPDATE SET
                                temperature_2m = EXCLUDED.temperature_2m,
                                relative_humidity_2m = EXCLUDED.relative_humidity_2m,
                                wind_speed_10m = EXCLUDED.wind_speed_10m,
                                surface_pressure = EXCLUDED.surface_pressure
                            WHERE (
                                weather_observations.temperature_2m,
                                weather_observations.relative_humidity_2m,
                                weather_observations.wind_speed_10m,
                                weather_observations.surface_pressure
                            ) IS DISTINCT FROM (
                                EXCLUDED.temperature_2m,
                                EXCLUDED.relative_humidity_2m,
                                EXCLUDED.wind_speed_10m,
                                EXCLUDED.surface_pressure
                            )
                            """,
                            [
                                (
                                    row[0], source_id, row[1], row[2],
                                    row[3], row[4], row[5]
                                )
                                for row in batch_rows
                            ],
                        )
                        affected_rows = cursor.rowcount
                        connection.commit()

                    total_prepared_rows += len(batch_rows)
                    total_affected_rows += max(affected_rows, 0)
                    total_batches += 1
                    print(
                        f"Batch {total_batches}: {len(batch)} coordinate pairs, "
                        f"{len(batch_rows)} location-hour rows prepared, "
                        f"{affected_rows} database rows inserted/updated; "
                        f"raw saved: {raw_path.name}",
                        flush=True,
                    )
            finally:
                session.close()

    print("\nHISTORICAL WEATHER INGESTION SUMMARY")
    print("=" * 65)
    print(f"Coordinate batches completed: {total_batches}")
    print(f"Weather rows prepared: {total_prepared_rows}")
    if dry_run:
        print("DRY RUN: no weather rows were inserted into PostgreSQL.")
    else:
        print(f"Weather source ID: {source_id}")
        print(f"Database rows inserted/updated: {total_affected_rows}")
        print("Historical weather ingestion completed.")
    print("Existing forecast weather source and rows were not modified.")


def main():
    parser = argparse.ArgumentParser(
        description="Fetch hourly historical weather for sensor locations."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and save API responses without inserting weather rows.",
    )
    parser.add_argument(
        "--limit-locations",
        type=int,
        default=None,
        help="Limit the number of distinct coordinate pairs (for smoke tests).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=BATCH_SIZE,
        help="Number of coordinate pairs per Open-Meteo request.",
    )
    parser.add_argument(
        "--recent-days",
        type=int,
        default=None,
        help=(
            "Update only this many completed UTC days ending no later than "
            "yesterday. Omit for a full historical backfill."
        ),
    )
    args = parser.parse_args()

    if args.limit_locations is not None and args.limit_locations < 1:
        parser.error("--limit-locations must be at least 1.")
    if not 1 <= args.batch_size <= 50:
        parser.error("--batch-size must be between 1 and 50.")
    if args.recent_days is not None and args.recent_days < 1:
        parser.error("--recent-days must be at least 1.")

    ingest(
        dry_run=args.dry_run,
        limit_locations=args.limit_locations,
        batch_size=args.batch_size,
        recent_days=args.recent_days,
    )


if __name__ == "__main__":
    main()
