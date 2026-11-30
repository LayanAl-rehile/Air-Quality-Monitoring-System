# STEP 3 - Open-Meteo Weather Ingestion
# Purpose: Collect hourly weather data and insert it into PostgreSQL.
# Uses the original Step 2 database schema.

import json
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from db_config import get_db_config
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


API_URL = "https://api.open-meteo.com/v1/forecast"

LATITUDE = 48.53
LONGITUDE = 9.2

VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "surface_pressure",
]


def ingest_weather():

    print("STEP 3 - Open-Meteo Weather Ingestion")
    print("=" * 50)


    # 1. Collect hourly weather data.
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "hourly": ",".join(VARIABLES),
        "forecast_days": 1,
        "timezone": "UTC",
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=30,
        headers={"User-Agent": "AirQualityMonitoringProject/1.0"},
    )

    response.raise_for_status()
    data = response.json()

    hourly = data["hourly"]
    timestamps = hourly["time"]

    for variable in VARIABLES:
        if len(hourly[variable]) != len(timestamps):
            raise ValueError(f"Unexpected data length: {variable}")

    print("Open-Meteo collection successful!")
    print(f"Hourly records received: {len(timestamps)}")

    # 2. Preserve the original API response.
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    collected_at = datetime.now(timezone.utc)

    raw_file = RAW_DIR / (
        "open_meteo_"
        + collected_at.strftime("%Y%m%d_%H%M%S_%f")
        + ".json"
    )

    with open(raw_file, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print(f"Raw data saved: {raw_file.name}")

    # 3. Connect to PostgreSQL.
    with psycopg.connect(
        **get_db_config(),
        connect_timeout=10,
    ) as connection:

        with connection.cursor() as cursor:

            # Get Open-Meteo source ID.
            cursor.execute(
                """
                SELECT source_id
                FROM data_sources
                WHERE source_name = %s
                """,
                ("Open-Meteo Weather",),
            )

            result = cursor.fetchone()

            if result is None:
                raise RuntimeError("Open-Meteo source is not registered.")

            source_id = result[0]

            # 4. Find or create the weather reference location.
            cursor.execute(
                """
                SELECT location_id
                FROM locations
                WHERE latitude = %s
                  AND longitude = %s
                  AND altitude IS NULL
                  AND country_code = 'DE'
                ORDER BY location_id
                LIMIT 1
                """,
                (LATITUDE, LONGITUDE),
            )

            location = cursor.fetchone()

            if location:
                location_id = location[0]

            else:
                cursor.execute(
                    """
                    INSERT INTO locations
                        (latitude, longitude, altitude, country_code)
                    VALUES (%s, %s, NULL, 'DE')
                    RETURNING location_id
                    """,
                    (LATITUDE, LONGITUDE),
                )

                location_id = cursor.fetchone()[0]

            # 5. Insert hourly weather observations.
            new_records = 0

            for index, timestamp in enumerate(timestamps):

                # API timestamps are UTC because timezone="UTC".
                observed_at = datetime.fromisoformat(timestamp)

                values = [
                    hourly[variable][index]
                    for variable in VARIABLES
                ]

                cursor.execute(
                    """
                    INSERT INTO weather_observations
                        (
                            location_id,
                            source_id,
                            observed_at,
                            temperature_2m,
                            relative_humidity_2m,
                            wind_speed_10m,
                            surface_pressure
                        )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT
                        (location_id, source_id, observed_at)
                    DO NOTHING
                    RETURNING weather_id
                    """,
                    (
                        location_id,
                        source_id,
                        observed_at,
                        *values,
                    ),
                )

                if cursor.fetchone():
                    new_records += 1

    print("\nDatabase insertion successful!")
    print(f"Source ID: {source_id}")
    print(f"Location ID: {location_id}")
    print(f"Hourly records processed: {len(timestamps)}")
    print(f"New weather observations: {new_records}")
    print(f"Existing observations skipped: {len(timestamps) - new_records}")

    print("\nSTEP 3 - Open-Meteo ingestion completed.")


if __name__ == "__main__":
    ingest_weather()