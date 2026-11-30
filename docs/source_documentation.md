# Data Source Documentation

## 1. Project Data Sources

The project, **Air Quality Monitoring, Analysis, and IoT Sensor Data Validation System**, uses public data sources to collect particulate matter measurements and enrich them with weather information.

### 1.1 Sensor.Community API

Sensor.Community provides measurements collected from distributed air quality monitoring sensors.

The project uses two API endpoints:

- V1: https://data.sensor.community/static/v1/data.json
- V2: https://data.sensor.community/static/v2/data.json

Both endpoints were tested successfully and returned HTTP 200 responses.

The collected data includes sensor measurements such as:

- P1: PM10
- P2: PM2.5
- Temperature
- Humidity
- Pressure

The API responses contain nested JSON records, including sensor information, location details, timestamps, and measurement values.

### 1.2 Open-Meteo API

Open-Meteo provides weather information used to enrich the air quality measurements.

API endpoint:

https://api.open-meteo.com/v1/forecast

The current Step 3 implementation requests the following hourly weather variables:

- temperature_2m
- relative_humidity_2m
- wind_speed_10m
- surface_pressure

An initial API test was successful.

In the current Step 3 implementation, hourly weather data is collected for one fixed reference location in Germany (48.53, 9.20). It is not yet matched individually to sensor coordinates and timestamps; that integration remains future processing work.

## 2. Data Collection Method

The project uses HTTP GET requests to retrieve JSON responses from public APIs.

The Python collector retrieves data from both Sensor.Community V1 and V2 endpoints and preserves the original response data as raw JSON files without filtering or transforming individual records.

The initial collection is performed globally without geographic filtering. Geographic filtering for Germany is applied during Step 3 database ingestion.

To improve data persistence reliability, the collector first writes each API response to a temporary `.json.partial` file. After successful JSON serialization, the temporary file is renamed to the final `.json` filename.

This approach reduces the risk of incomplete files being published as valid raw snapshots if writing is interrupted.

The collector is packaged in a Docker container. The project's Docker Compose configuration mounts the host `./data` directory to `/app/data`, allowing collected raw files to remain accessible outside the container.

## 3. Initial Data Collection Results

The initial raw data collection produced the following results:

| Source | Records Collected |
|---|---:|
| Sensor.Community V1 | 39,051 |
| Sensor.Community V2 | 17,570 |
| Total | 56,621 |

These numbers represent records from two separate API snapshots. They should not be interpreted as unique observations because overlap may exist between the sources.

A later containerized collection test produced:

| Source | Records Collected |
|---|---:|
| Sensor.Community V1 | 39,246 |
| Sensor.Community V2 | 17,703 |

The collected files were saved in the project's `data/raw` directory.

The Docker volume mount was verified by confirming that files created inside the container were accessible from the host machine.

These results represent earlier collection tests and do not describe the complete current archive inventory.

## 4. Data Generation and Update Frequency

Sensor.Community measurements originate from distributed IoT sensors. The V1 and V2 endpoints provide JSON snapshots containing sensor records and measurement information.

The project has tested the endpoints at different times and observed changes in the returned records and timestamps. However, these tests do not establish a guaranteed update interval for every individual sensor.

The container uses `src/scheduled_ingestion.py` to launch the integrated Step 3 pipeline immediately when started.

After each completed or failed pipeline cycle, the scheduler waits 3,600 seconds before starting the next cycle.

Therefore, the interval between cycle start times may exceed one hour by the duration of the previous execution.

The one-hour interval is the project's selected polling schedule. It must not be interpreted as a guaranteed upstream sensor measurement or update frequency.

The exact upstream update frequency and any endpoint-specific limitations should be documented only when supported by source documentation.

## 5. Rate Limits and Fair-Use Considerations

The collector uses public API endpoints.

The project follows responsible API usage practices:

- Avoid unnecessary repeated requests.
- Use a controlled polling schedule.
- Handle connection errors and temporary API failures.
- Avoid excessive requests to upstream services.

A specific numerical rate limit for the Sensor.Community endpoints has not yet been confirmed. No numerical limit is assumed without supporting documentation.

The Open-Meteo API is also subject to its published usage terms and fair-use limits. These must be considered when implementing automated weather-data requests.

## 6. Data Provenance and Potential Data Quality Issues

Several data quality and provenance issues were identified during the initial inspection:

1. **Different sensor types:** The dataset contains multiple sensor models, which may provide different measurement types.
2. **Missing measurements:** Not every sensor record contains all measurement fields.
3. **Nested JSON structure:** Sensor measurements are stored inside nested arrays and require flattening during processing.
4. **Duplicate identifiers:** Repeated record identifiers were observed in V2 snapshots. Some repeated identifiers contain additional measurements, while others may contain conflicting values.
5. **Overlapping observations:** Some observations appear in both V1 and V2, requiring careful source identification.
6. **Measurement reliability:** Sensor readings may contain abnormal values or spikes that require validation.
7. **Geographic coverage:** The initial API responses contain records from multiple countries. The project retains global raw data and applies Germany filtering during database ingestion.
8. **Snapshot limitations:** Each collection represents the data returned by the endpoint at the time of the request. The collected snapshots should not be treated as a complete historical record of all sensor measurements.
9. **Incomplete raw files:** A V2 JSON snapshot was found to be truncated. The incomplete file was retained for provenance purposes and excluded from normal ingestion.

### Open-Meteo Data Provenance

Open-Meteo provides weather data derived from numerical weather prediction models rather than direct measurements from Sensor.Community sensors.

The weather data may differ in spatial and temporal resolution from the sensor measurements.

These differences will be considered during data integration to ensure appropriate matching between air quality observations and weather information.

The current Open-Meteo API request leaves `wind_speed_unit` at its default, so `wind_speed_10m` is returned in km/h. This unit must be considered during later analysis.

## 7. Containerization and Automated Collection

Because the project uses live public API endpoints, the Python producer/collector service is containerized using Docker.

The Docker image uses a Python base image and installs the required dependencies listed in `requirements.txt`.

The container includes:

- `src/ingest_sensor_data.py` — retrieves Sensor.Community V1 and V2 data and saves raw JSON snapshots using temporary `.json.partial` files before publishing the final `.json` files.
- `src/scheduled_ingestion.py` — launches the integrated Step 3 pipeline immediately and waits one hour after each cycle before running the next one.
- `Step_3_Automated_Ingestion/step3_automated_pipeline.py` — coordinates source registration, Sensor.Community data collection, sensor database ingestion, and Open-Meteo weather ingestion.

The project includes a root `compose.yaml` file that configures the pipeline container.

The Docker Compose configuration:

- Builds the image using the project's Dockerfile.
- Connects the container to PostgreSQL running on the host machine.
- Mounts `./data` to `/app/data`.
- Mounts `./Step_3_Automated_Ingestion/reports` to the corresponding reports directory inside the container.
- Uses a restart policy to restart the container when appropriate.

PostgreSQL must be running separately because the current Docker Compose configuration does not create or start a PostgreSQL database service.

Earlier Docker tests confirmed successful Sensor.Community collection and persistent raw-data storage through volume mounting.

These historical collection results do not independently verify the latest integrated PostgreSQL pipeline.

The scheduled process continues running while the container remains active. Stopping the container also stops the scheduled process.

## 8. Current Status

The following activities have been completed:

- Project idea and data sources selected.
- Sensor.Community V1 and V2 API connectivity tested successfully.
- Open-Meteo API connectivity tested successfully.
- Initial global raw data collection completed.
- Raw JSON structure inspected.
- Initial duplicate and overlapping-observation inspection performed.
- Python collector implemented.
- Dockerfile and required dependencies configured.
- Docker image built successfully in earlier testing.
- Containerized collector executed successfully in earlier testing.
- Docker volume mount verified.
- Hourly scheduled collection implemented and its initial cycle tested.
- The Docker image was successfully rebuilt and tested on November 25, 2026.
- The collector successfully retrieved 39,121 records from V1 and 17,724 records from V2 during that test.
- The newly collected JSON files were verified in the host `data/raw` directory.
- Data source update frequencies and the project's collection interval documented.
- API fair-use considerations and Open-Meteo usage limits documented.
- Data provenance and potential data quality issues documented.
- Collector error-handling and scheduler logic reviewed.
- Implementation and testing evidence organized and preserved in `docs/evidence`.
- Raw JSON saving improved through temporary `.json.partial` files.
- One incomplete V2 raw file identified and isolated.
- Step 3 JSON-reading error handling improved to report unreadable files.
- The updated raw-data archive and Step 3 reports checked for JSON validity.

Live end-to-end testing was successfully completed on December 1, 2026, using PostgreSQL 18 and Docker. The integrated pipeline completed successfully with zero database insertion errors.

## 9. Updated Docker Verification

On November 25, 2026, the Docker image was successfully rebuilt and tested using the Python collector.

The container successfully collected data from both Sensor.Community API endpoints.

| Source | Records Collected |
|---|---:|
| Sensor.Community V1 | 39,121 |
| Sensor.Community V2 | 17,724 |
| Total | 56,845 |

The collection cycle completed successfully, and two new JSON files were saved:

- `sensor_community_v1_20261125_142012.json`
- `sensor_community_v2_20261125_142019.json`

Both files were verified in the host project's `data/raw` directory, confirming that Docker volume mounting and persistent raw-data storage were functioning during this test.

The container was manually stopped using Ctrl+C after the successful collection cycle.

This section documents the November 25 historical Docker verification. It does not claim that the current integrated pipeline was rerun with a live PostgreSQL connection during the latest review.

## 10. Data Source Update Frequency

According to the Sensor.Community API documentation referenced by the project:

- **V1:** Provides sensor measurements from the last five minutes.
- **V2:** Provides average measurements per sensor over the last five minutes.

These five-minute windows do not guarantee that every individual sensor produces new measurements exactly every five minutes.

Open-Meteo provides hourly weather data derived from numerical weather prediction models. The underlying weather models may have different update frequencies.

The current container scheduler launches the integrated collection-and-ingestion pipeline immediately when started, then waits 3,600 seconds after each completed or failed cycle before starting another cycle.

This is a delay after completion, not a strict start-to-start interval.

Since Sensor.Community provides measurements covering a shorter time window than the project's collection interval, some observations may be missed between collection cycles.

This limitation will be considered during subsequent data processing and historical data management.

## 11. API Rate Limits and Fair-Use

### Sensor.Community API

The project uses Sensor.Community V1 and V2 endpoints to collect environmental sensor measurements.

A specific numerical rate limit for these endpoints has not been confirmed from the reviewed official documentation.

The collector uses an identifying User-Agent header and a controlled polling schedule to avoid unnecessary or excessive API requests.

### Open-Meteo Weather API

The Open-Meteo Terms of Use referenced by the project document the following free non-commercial usage limits:

- Fewer than 600 API requests per minute.
- Fewer than 5,000 API requests per hour.
- Fewer than 10,000 API requests per day.

The project is intended to comply with the applicable usage limits and data attribution requirements.

### References

- Sensor.Community API Documentation: https://github.com/opendata-stuttgart/meta/wiki/EN-APIs
- Open-Meteo Terms of Use: https://open-meteo.com/en/terms

## 12. Error Handling and Reliability

The Python collector includes basic error-handling mechanisms to improve data collection reliability.

The collector checks HTTP response status, validates that the API response contains a JSON list, and handles connection, processing, and file-saving errors.

Each collection attempt returns a Boolean value (`True` or `False`) indicating whether the operation succeeded or failed.

To prevent incomplete raw snapshots from being published, the collector writes the response to a temporary `.json.partial` file before renaming it to the final `.json` filename.

During Step 3 ingestion, invalid or unreadable JSON files are reported with a warning and counted as errors.

The ingestion script processes the latest V1 and V2 snapshots by default. It does not automatically fall back to an older snapshot if the latest one is invalid.

Files renamed with the `.json.incomplete` extension are excluded from normal ingestion because the ingestion file selection matches filenames ending in `.json`.

The integrated pipeline reports failed stages, while the container scheduler waits for the next scheduled cycle after completion or failure.

Automatic retry and exponential backoff mechanisms have not been implemented in the current version. These may be considered as future improvements.

Historical Docker testing confirmed successful collection from both Sensor.Community endpoints. 

## 13. Current Archive Inventory and Integrity

As of December 1, 2026, the reviewed project archive contains:

| File Category | Count |
|---|---:|
| Valid Sensor.Community V1 raw JSON snapshots | 11 |
| Valid Sensor.Community V2 raw JSON snapshots | 10 |
| Isolated incomplete Sensor.Community V2 file | 1 |
| Valid Open-Meteo raw JSON snapshots | 11 |
| Valid Step 3 JSON ingestion reports | 15 |

The incomplete V2 file is retained under the filename:

`sensor_community_v2_20261130_164311.json.incomplete`

This file was found to contain truncated JSON data and was renamed to prevent the ingestion script from treating it as a normal `.json` snapshot.

The remaining 32 active raw JSON files and 15 Step 3 JSON reports passed JSON-format validation during the archive review.

The incomplete file is excluded from these validity counts but preserved for provenance and troubleshooting.

These checks confirm the readability of the archived JSON files. They do not represent a new live API collection, PostgreSQL insertion, or Docker end-to-end execution.