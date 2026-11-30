
import requests
import json
from pathlib import Path
from datetime import datetime, timezone

SOURCES = {
    "V1": "https://data.sensor.community/static/v1/data.json",
    "V2": "https://data.sensor.community/static/v2/data.json",
}

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Raw data storage directory
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)



def ingest_source(name, url):
    print(f"\nCollecting Sensor.Community {name} data...")

    try:
        response = requests.get(
            url,
            timeout=60,
            headers={"User-Agent": "AirQualityMonitoringProject/1.0"}
        )

        response.raise_for_status()
        data = response.json()

        if not isinstance(data, list):
            raise ValueError("Unexpected API response format")

        timestamp = datetime.now(timezone.utc)
        filename = (
            f"sensor_community_{name.lower()}_"
            f"{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        )

        file_path = RAW_DIR / filename

        # Save data to a temporary file first.
        temp_path = file_path.with_suffix(".json.partial")
    
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
         
         # Publish the JSON file only after writing is complete.
        temp_path.replace(file_path)

        print("Collection successful!")
        print(f"Source: {name}")
        print(f"Records collected: {len(data)}")
        print(f"Saved file: {file_path}")

        return True

    except requests.RequestException as error:
        print(f"Connection error for {name}: {error}")
        return False

    except (ValueError, OSError) as error:
        print(f"Processing or saving error for {name}: {error}")
        return False



if __name__ == "__main__":
    print("AIR QUALITY DATA INGESTION")
    print("=" * 40)

    for name, url in SOURCES.items():
        ingest_source(name, url)

    print("\nData ingestion process completed.")
