
import requests

SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}

BOUNDS = {
    "min_lat": 47.27,
    "max_lat": 55.06,
    "min_lon": 5.87,
    "max_lon": 15.04,
}


def inside_germany_bounds(location):
    try:
        lat = float(location["latitude"])
        lon = float(location["longitude"])

        return (
            BOUNDS["min_lat"] <= lat <= BOUNDS["max_lat"]
            and BOUNDS["min_lon"] <= lon <= BOUNDS["max_lon"]
        )
    except (KeyError, TypeError, ValueError):
        return False


def analyze(name, url):
    print(f"\n========== {name} ==========")

    response = requests.get(url, timeout=60)
    response.raise_for_status()
    records = response.json()

    germany_ids = set()
    pm10_ids = set()
    pm25_ids = set()
    both_ids = set()
    country_code_count = 0
    bounds_count = 0

    for record in records:
        location = record.get("location") or {}
        sensor = record.get("sensor") or {}
        sensor_id = sensor.get("id")

        if sensor_id is None:
            continue

        country = location.get("country")
        in_bounds = inside_germany_bounds(location)

        if country == "DE":
            country_code_count += 1

        if in_bounds:
            bounds_count += 1

        # Prefer the explicit country code when available.
        # Use the approximate bounds only if country is missing.
        in_germany = country == "DE" or (
            country is None and in_bounds
        )

        if not in_germany:
            continue

        germany_ids.add(sensor_id)

        values = {
            item.get("value_type")
            for item in record.get("sensordatavalues", [])
        }

        has_pm10 = "P1" in values
        has_pm25 = "P2" in values

        if has_pm10:
            pm10_ids.add(sensor_id)

        if has_pm25:
            pm25_ids.add(sensor_id)

        if has_pm10 and has_pm25:
            both_ids.add(sensor_id)

    print(f"Total records: {len(records)}")
    print(f"Records with country code DE: {country_code_count}")
    print(f"Records inside approximate bounds: {bounds_count}")
    print(f"Unique Germany sensor IDs: {len(germany_ids)}")
    print(f"Sensors reporting PM10 (P1): {len(pm10_ids)}")
    print(f"Sensors reporting PM2.5 (P2): {len(pm25_ids)}")
    print(f"Sensors reporting BOTH: {len(both_ids)}")


if __name__ == "__main__":
    for name, url in SOURCES.items():
        try:
            analyze(name, url)
        except Exception as error:
            print(f"{name} failed: {error}")

    print("\nGermany PM sensor check completed.")
