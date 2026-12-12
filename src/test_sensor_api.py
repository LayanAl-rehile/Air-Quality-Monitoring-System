
import requests

API_URL = "https://data.sensor.community/static/v1/data.json"

try:
    response = requests.get(API_URL, timeout=30)

    print("HTTP Status Code:", response.status_code)
    response.raise_for_status()

    data = response.json()

    print("Connection successful!")
    print("Number of records:", len(data))

    if data:
        print("\nFirst record:")
        print(data[0])

        print("\nAvailable fields:")
        print(data[0].keys())

except requests.exceptions.RequestException as error:
    print("Connection error:", error)

except ValueError as error:
    print("JSON parsing error:", error)
