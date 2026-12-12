
import requests
from collections import Counter

SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}


def analyze(name, url):
    print(f"\n========== {name} ==========")

    response = requests.get(url, timeout=60)
    response.raise_for_status()
    records = response.json()

    country_counts = Counter()
    saudi_ids = set()
    pm10_ids = set()
    pm25_ids = set()
    both_ids = set()
    saudi_records = 0
    missing_country = 0

    for record in records:
        location = record.get("location") or {}
        country = location.get("country")

        if country:
            country_counts[str(country).upper()] += 1
        else:
            missing_country += 1

        if str(country).upper() != "SA":
            continue

        saudi_records += 1

        sensor_id = (record.get("sensor") or {}).get("id")
        if sensor_id is None:
            continue

        saudi_ids.add(sensor_id)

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

    print(f"Total API records: {len(records)}")
    print(f"Records with country code SA: {saudi_records}")
    print(f"Records with missing country: {missing_country}")
    print(f"Unique Saudi sensor IDs: {len(saudi_ids)}")
    print(f"Sensors reporting PM10 (P1): {len(pm10_ids)}")
    print(f"Sensors reporting PM2.5 (P2): {len(pm25_ids)}")
    print(f"Sensors reporting BOTH: {len(both_ids)}")

    print("\nMost common country codes:")
    for country, count in country_counts.most_common(10):
        print(f"  {country}: {count}")


if __name__ == "__main__":
    for name, url in SOURCES.items():
        try:
            analyze(name, url)
        except Exception as error:
            print(f"{name} failed: {error}")

    print("\nSaudi Arabia coverage check completed.")
