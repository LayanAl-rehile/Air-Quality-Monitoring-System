
import requests
from collections import Counter

SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}

# Approximate geographic bounding box for Germany.
# This is an initial screening, not an exact country-boundary test.
GERMANY_BOUNDS = {
    "min_lat": 47.27,
    "max_lat": 55.06,
    "min_lon": 5.87,
    "max_lon": 15.04,
}


def get_location(record):
    location = record.get("location") or {}

    try:
        lat = float(location.get("latitude"))
        lon = float(location.get("longitude"))
        return lat, lon
    except (TypeError, ValueError):
        return None, None


def is_in_germany_bounds(lat, lon):
    if lat is None or lon is None:
        return False

    return (
        GERMANY_BOUNDS["min_lat"] <= lat <= GERMANY_BOUNDS["max_lat"]
        and GERMANY_BOUNDS["min_lon"] <= lon <= GERMANY_BOUNDS["max_lon"]
    )


def analyze_source(name, url):
    print(f"\n{'=' * 55}")
    print(f"Analyzing Sensor.Community {name}")
    print("=" * 55)

    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        records = response.json()

        if not isinstance(records, list):
            print("Unexpected API response format.")
            return

        germany_records = []
        sensor_ids = set()
        measurement_types = Counter()
        sensor_types = Counter()

        for record in records:
            lat, lon = get_location(record)

            if not is_in_germany_bounds(lat, lon):
                continue

            germany_records.append(record)

            sensor_id = record.get("sensor", {}).get("id")
            if sensor_id is not None:
                sensor_ids.add(sensor_id)

            sensor_type = (
                record.get("sensor", {})
                .get("sensor_type", {})
                .get("name", "Unknown")
            )
            sensor_types[sensor_type] += 1

            for item in record.get("sensordatavalues", []):
                value_type = item.get("value_type", "Unknown")
                measurement_types[value_type] += 1

        print(f"Total API records: {len(records)}")
        print(f"Records inside Germany's approximate bounds: {len(germany_records)}")
        print(f"Distinct sensor IDs inside bounds: {len(sensor_ids)}")

        print("\nMeasurement types found:")
        if measurement_types:
            for measurement, count in measurement_types.most_common():
                print(f"  {measurement}: {count}")
        else:
            print("  No measurement types found.")

        print("\nSensor types found:")
        if sensor_types:
            for sensor_type, count in sensor_types.most_common():
                print(f"  {sensor_type}: {count}")
        else:
            print("  No sensor types found.")

    except requests.RequestException as error:
        print(f"API request failed: {error}")
    except ValueError as error:
        print(f"Could not read JSON response: {error}")


if __name__ == "__main__":
    for name, url in SOURCES.items():
        analyze_source(name, url)

    print("\nInitial coverage check completed.")
