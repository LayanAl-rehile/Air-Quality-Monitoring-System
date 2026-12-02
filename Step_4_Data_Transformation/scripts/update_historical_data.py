import json
import sys
from pathlib import Path
from datetime import datetime

import psycopg


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

STEP3_DIR = PROJECT_ROOT / "Step_3_Automated_Ingestion"
sys.path.insert(0, str(STEP3_DIR))

from db_config import get_db_config


SOURCE_NAMES = {
    "v1": "Sensor.Community V1",
    "v2": "Sensor.Community V2",
}


def to_number(value):
    if value is None or str(value).strip() == "":
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def parse_timestamp(value):
    if not value:
        return None

    try:
        return datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        ).replace(tzinfo=None)
    except ValueError:
        return None


def get_source_id(cursor, source_name):
    cursor.execute(
        """
        SELECT source_id
        FROM data_sources
        WHERE source_name = %s
        """,
        (source_name,)
    )

    result = cursor.fetchone()

    if result is None:
        raise ValueError(f"Source not registered: {source_name}")

    return result[0]


def get_or_create_location(cursor, location):
    latitude = to_number(location.get("latitude"))
    longitude = to_number(location.get("longitude"))
    altitude = to_number(location.get("altitude"))
    country = location.get("country")

    if latitude is None or longitude is None:
        return None

    if not (-90 <= latitude <= 90):
        return None

    if not (-180 <= longitude <= 180):
        return None

    cursor.execute(
        """
        SELECT location_id
        FROM locations
        WHERE latitude = %s
          AND longitude = %s
          AND altitude IS NOT DISTINCT FROM %s
          AND country_code IS NOT DISTINCT FROM %s
        LIMIT 1
        """,
        (latitude, longitude, altitude, country)
    )

    result = cursor.fetchone()

    if result:
        return result[0]

    cursor.execute(
        """
        INSERT INTO locations (
            latitude, longitude, altitude, country_code
        )
        VALUES (%s, %s, %s, %s)
        RETURNING location_id
        """,
        (latitude, longitude, altitude, country)
    )

    return cursor.fetchone()[0]


def upsert_sensor(cursor, record, source_id, location_id):
    sensor = record.get("sensor") or {}
    sensor_type = sensor.get("sensor_type") or {}

    external_sensor_id = sensor.get("id")

    if external_sensor_id is None:
        return None

    cursor.execute(
        """
        INSERT INTO sensors (
            external_sensor_id,
            sensor_type,
            manufacturer,
            location_id,
            source_id
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (external_sensor_id, source_id)
        DO UPDATE SET
            sensor_type = EXCLUDED.sensor_type,
            manufacturer = EXCLUDED.manufacturer,
            location_id = EXCLUDED.location_id
        RETURNING sensor_id
        """,
        (
            external_sensor_id,
            sensor_type.get("name"),
            sensor_type.get("manufacturer"),
            location_id,
            source_id
        )
    )

    return cursor.fetchone()[0]


def upsert_observation(
    cursor, record, sensor_id, source_id, location_id
):
    observed_at = parse_timestamp(record.get("timestamp"))

    if observed_at is None:
        return None

    external_record_id = record.get("id")

    if external_record_id is None:
        return None

    cursor.execute(
        """
        INSERT INTO observations (
            external_record_id,
            sensor_id,
            source_id,
            observed_at,
            sampling_rate,
            location_id
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (external_record_id, source_id)
        DO UPDATE SET
            sensor_id = EXCLUDED.sensor_id,
            observed_at = EXCLUDED.observed_at,
            sampling_rate = EXCLUDED.sampling_rate,
            location_id = EXCLUDED.location_id
        RETURNING observation_id
        """,
        (
            external_record_id,
            sensor_id,
            source_id,
            observed_at,
            to_number(record.get("sampling_rate")),
            location_id
        )
    )

    return cursor.fetchone()[0]


def upsert_measurements(cursor, record, observation_id):
    measurements = record.get("sensordatavalues") or []
    inserted_count = 0

    if not isinstance(measurements, list):
        return 0

    for measurement in measurements:

        if not isinstance(measurement, dict):
            continue

        measurement_type = measurement.get("value_type")
        measurement_value = to_number(measurement.get("value"))

        if not measurement_type:
            continue

        cursor.execute(
            """
            INSERT INTO measurements (
                observation_id,
                measurement_type,
                measurement_value
            )
            VALUES (%s, %s, %s)
            ON CONFLICT (observation_id, measurement_type)
            DO UPDATE SET
                measurement_value = EXCLUDED.measurement_value
            """,
            (
                observation_id,
                measurement_type,
                measurement_value
            )
        )

        inserted_count += 1

    return inserted_count


def update_historical_data():

    print("STEP 4 - Historical Data Update")
    print("=" * 50)

    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw directory not found: {RAW_DIR}")

    raw_files = sorted(RAW_DIR.glob("sensor_community_*.json"))

    if not raw_files:
        raise FileNotFoundError("No Sensor.Community files found.")

    total_records = 0
    total_measurements = 0
    skipped_records = 0

    db_config = get_db_config()

    with psycopg.connect(**db_config) as connection:

        with connection.cursor() as cursor:

            for file_path in raw_files:

                filename = file_path.name.lower()

                if "_v1_" in filename:
                    source_name = SOURCE_NAMES["v1"]
                elif "_v2_" in filename:
                    source_name = SOURCE_NAMES["v2"]
                else:
                    print(f"Skipped unknown source: {file_path.name}")
                    continue

                print(f"\nUpdating from: {file_path.name}")

                source_id = get_source_id(cursor, source_name)

                with open(file_path, "r", encoding="utf-8") as raw_file:
                    records = json.load(raw_file)

                if not isinstance(records, list):
                    print("Skipped: unexpected JSON format.")
                    continue

                for record in records:

                    if not isinstance(record, dict):
                        skipped_records += 1
                        continue

                    location = record.get("location") or {}

                    location_id = get_or_create_location(
                        cursor, location
                    )

                    if location_id is None:
                        skipped_records += 1
                        continue

                    sensor_id = upsert_sensor(
                        cursor, record, source_id, location_id
                    )

                    if sensor_id is None:
                        skipped_records += 1
                        continue

                    observation_id = upsert_observation(
                        cursor,
                        record,
                        sensor_id,
                        source_id,
                        location_id
                    )

                    if observation_id is None:
                        skipped_records += 1
                        continue

                    count = upsert_measurements(
                        cursor, record, observation_id
                    )

                    total_records += 1
                    total_measurements += count

        connection.commit()

    print("\nHISTORICAL UPDATE SUMMARY")
    print("=" * 50)
    print(f"Records processed: {total_records}")
    print(f"Measurements upserted: {total_measurements}")
    print(f"Skipped records: {skipped_records}")
    print("\nHistorical data update completed successfully.")


if __name__ == "__main__":
    update_historical_data()