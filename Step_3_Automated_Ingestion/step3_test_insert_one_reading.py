# STEP 3 - Single Reading Insertion Test
# Purpose: Test inserting one German PM sensor reading.
# Uses the original Step 2 schema without modification.

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psycopg

from db_config import get_db_config


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"



def main():

    print("STEP 3 - Single Reading Insertion Test")
    print("=" * 50)


    files = sorted(RAW_DIR.glob("sensor_community_v1_*.json"))

    if not files:
        raise FileNotFoundError("No V1 JSON files found.")

    with open(files[-1], encoding="utf-8") as file:
        records = json.load(file)

    # Select one German sensor with PM measurements.
    selected = None

    for record in records:

        location = record.get("location") or {}
        values = record.get("sensordatavalues") or []

        measurement_types = {
            item.get("value_type") for item in values
        }

        if (
            location.get("country") == "DE"
            and ("P1" in measurement_types or "P2" in measurement_types)
        ):
            selected = record
            break

    if selected is None:
        raise RuntimeError("No German PM reading found.")

    location = selected["location"]
    sensor = selected["sensor"]
    sensor_type = sensor.get("sensor_type") or {}

    with psycopg.connect(
        **get_db_config(),
        connect_timeout=5
    ) as connection:

        with connection.cursor() as cursor:

            # 1. Get the actual V1 source ID.
            cursor.execute(
                """
                SELECT source_id
                FROM data_sources
                WHERE source_name = %s
                """,
                ("Sensor.Community V1",)
            )

            source = cursor.fetchone()

            if source is None:
                raise RuntimeError("V1 source is not registered.")

            source_id = source[0]

            # 2. Find or create the location.
            latitude = Decimal(str(location["latitude"]))
            longitude = Decimal(str(location["longitude"]))

            altitude = location.get("altitude")
            altitude = (
                Decimal(str(altitude))
                if altitude is not None else None
            )

            cursor.execute(
                """
                SELECT location_id
                FROM locations
                WHERE latitude = %s
                  AND longitude = %s
                  AND altitude IS NOT DISTINCT FROM %s
                  AND country_code = %s
                LIMIT 1
                """,
                (latitude, longitude, altitude, "DE")
            )

            existing_location = cursor.fetchone()

            if existing_location:
                location_id = existing_location[0]
            else:
                cursor.execute(
                    """
                    INSERT INTO locations
                        (latitude, longitude, altitude, country_code)
                    VALUES (%s, %s, %s, %s)
                    RETURNING location_id
                    """,
                    (latitude, longitude, altitude, "DE")
                )

                location_id = cursor.fetchone()[0]

            # 3. Create sensor under the V1 source.
            external_sensor_id = int(sensor["id"])

            cursor.execute(
                """
                INSERT INTO sensors
                    (external_sensor_id, sensor_type,
                     manufacturer, location_id, source_id)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (external_sensor_id, source_id)
                DO NOTHING
                """,
                (
                    external_sensor_id,
                    sensor_type.get("name"),
                    sensor_type.get("manufacturer"),
                    location_id,
                    source_id
                )
            )

            cursor.execute(
                """
                SELECT sensor_id
                FROM sensors
                WHERE external_sensor_id = %s
                  AND source_id = %s
                """,
                (external_sensor_id, source_id)
            )

            sensor_id = cursor.fetchone()[0]

            # 4. Insert the observation.
            observed_at = datetime.fromisoformat(
                selected["timestamp"]
            )

            cursor.execute(
                """
                INSERT INTO observations
                    (external_record_id, sensor_id,
                     source_id, observed_at, sampling_rate)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (external_record_id, source_id)
                DO NOTHING
                """,
                (
                    int(selected["id"]),
                    sensor_id,
                    source_id,
                    observed_at,
                    selected.get("sampling_rate")
                )
            )

            cursor.execute(
                """
                SELECT observation_id, sensor_id, observed_at
                FROM observations
                WHERE external_record_id = %s
                  AND source_id = %s
                """,
                (int(selected["id"]), source_id)
            )

            observation_id, saved_sensor_id, saved_time = (
                cursor.fetchone()
            )

            if (
                saved_sensor_id != sensor_id
                or saved_time != observed_at
            ):
                raise ValueError(
                    "Conflicting observation identity detected."
                )

            # 5. Insert PM measurements.
            measurement_count = 0

            for item in selected["sensordatavalues"]:

                measurement_type = item.get("value_type")

                if measurement_type not in ("P1", "P2"):
                    continue

                value = item.get("value")

                if value is None:
                    continue

                measurement_value = Decimal(str(value))

                cursor.execute(
                    """
                    SELECT measurement_value
                    FROM measurements
                    WHERE observation_id = %s
                      AND measurement_type = %s
                    """,
                    (observation_id, measurement_type)
                )

                existing = cursor.fetchone()

                if existing is not None:

                    if existing[0] != measurement_value:
                        raise ValueError(
                            "Conflicting measurement value detected."
                        )

                    continue

                cursor.execute(
                    """
                    INSERT INTO measurements
                        (observation_id,
                         measurement_type,
                         measurement_value)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        observation_id,
                        measurement_type,
                        measurement_value
                    )
                )

                measurement_count += 1

    print("Database insertion successful!")
    print(f"Source ID: {source_id}")
    print(f"Sensor ID: {sensor_id}")
    print(f"Observation ID: {observation_id}")
    print(f"New PM measurements: {measurement_count}")
    print("\nSTEP 3 - Test completed.")


if __name__ == "__main__":
    main()
    