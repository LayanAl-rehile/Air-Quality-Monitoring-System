
import requests
from datetime import datetime, timezone, timedelta
from collections import Counter

SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}

def parse_timestamp(value):
    if not value:
        return None

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        return timestamp.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def analyze_source(name, url):
    print(f"\n{'=' * 55}")
    print(f"Analyzing {name} data freshness")
    print("=" * 55)

    response = requests.get(url, timeout=60)
    response.raise_for_status()
    records = response.json()

    now = datetime.now(timezone.utc)
    timestamps = []
    sensor_latest = {}

    missing_timestamps = 0
    germany_records = 0
    pm_records = 0

    for record in records:
        location = record.get("location") or {}

        if str(location.get("country", "")).upper() != "DE":
            continue

        germany_records += 1

        sensor_id = (record.get("sensor") or {}).get("id")

        values = {
            item.get("value_type")
            for item in record.get("sensordatavalues", [])
        }

        if not ({"P1", "P2"} & values):
            continue

        pm_records += 1

        timestamp = parse_timestamp(record.get("timestamp"))

        if timestamp is None:
            missing_timestamps += 1
            continue

        timestamps.append(timestamp)

        if sensor_id is not None:
            previous = sensor_latest.get(sensor_id)

            if previous is None or timestamp > previous:
                sensor_latest[sensor_id] = timestamp

    if not timestamps:
        print("No valid German PM timestamps found.")
        print(f"German records: {germany_records}")
        print(f"PM records: {pm_records}")
        print(f"Missing timestamps: {missing_timestamps}")
        return

    ages = [(now - timestamp).total_seconds() / 3600
            for timestamp in timestamps]

    latest = max(timestamps)
    oldest = min(timestamps)

    print(f"Total API records: {len(records)}")
    print(f"German records: {germany_records}")
    print(f"German PM records: {pm_records}")
    print(f"Unique PM sensors with timestamps: {len(sensor_latest)}")
    print(f"Records with missing/invalid timestamps: {missing_timestamps}")

    print("\nTimestamp range:")
    print(f"Oldest reading (UTC): {oldest}")
    print(f"Newest reading (UTC): {latest}")
    print(f"Newest reading age: {(now - latest).total_seconds() / 60:.1f} minutes")

    print("\nReading freshness:")
    for hours in [1, 6, 24, 48, 168]:
        count = sum(age <= hours for age in ages)
        percentage = count / len(ages) * 100
        print(
            f"Within {hours} hours: "
            f"{count} records ({percentage:.1f}%)"
        )

    sensor_ages = [
        (now - timestamp).total_seconds() / 3600
        for timestamp in sensor_latest.values()
    ]

    print("\nLatest reading per sensor:")
    for hours in [1, 6, 24, 48, 168]:
        count = sum(age <= hours for age in sensor_ages)
        print(f"Sensors updated within {hours} hours: {count}")

    print("\nUTC reading counts by hour:")
    hourly = Counter(
        timestamp.strftime("%Y-%m-%d %H:00")
        for timestamp in timestamps
    )

    for hour, count in sorted(hourly.items())[-10:]:
        print(f"{hour}: {count}")


if __name__ == "__main__":
    for name, url in SOURCES.items():
        try:
            analyze_source(name, url)
        except Exception as error:
            print(f"{name} failed: {error}")

    print("\nData freshness check completed.")
