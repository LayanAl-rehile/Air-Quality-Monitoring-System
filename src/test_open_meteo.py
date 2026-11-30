
import requests

url = "https://api.open-meteo.com/v1/forecast"

params = {
    "latitude": 48.53,
    "longitude": 9.2,
    "hourly": [
        "temperature_2m",
        "relative_humidity_2m",
        "wind_speed_10m",
        "surface_pressure"
    ],
    "forecast_days": 1,
    "timezone": "auto"
}

try:
    response = requests.get(url, params=params, timeout=30)
    print("HTTP Status Code:", response.status_code)
    response.raise_for_status()

    data = response.json()

    print("Connection successful!")
    print("Available fields:", data.keys())
    print("Hourly variables:", data["hourly"].keys())
    print("First timestamp:", data["hourly"]["time"][0])

except requests.exceptions.RequestException as error:
    print("Connection error:", error)
