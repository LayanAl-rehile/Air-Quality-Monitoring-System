# Step 3 – Automated Data Ingestion & Orchestration

## 1. Overview

Step 3 collects air-quality and weather data and inserts the processed records into the six-table PostgreSQL schema delivered in Step 2.

Data sources:
- Sensor.Community V1
- Sensor.Community V2
- Open-Meteo Weather API

The sensor ingestion scope is Germany (`country == "DE"`). Raw API responses are preserved as JSON snapshots under the project-level `data/raw` directory.

## 2. Database and configuration

The scripts use the existing Step 2 tables:

1. `data_sources`
2. `locations`
3. `sensors`
4. `observations`
5. `measurements`
6. `weather_observations`

All Step 3 scripts share `db_config.py`. Configure these environment variables before running a database-connected script:

| Variable | Required | Default |
|---|---|---|
| `AIR_QUALITY_DB_HOST` | No | `127.0.0.1` |
| `AIR_QUALITY_DB_PORT` | No | `5432` |
| `AIR_QUALITY_DB_NAME` | No | `air_quality_final` |
| `AIR_QUALITY_DB_USER` | Yes | None |
| `AIR_QUALITY_DB_PASSWORD` | Yes | None |

The database role must be the PostgreSQL role that has access to the target database. Do not assume it is named `postgres`.

### Windows PowerShell example

```powershell
$env:AIR_QUALITY_DB_HOST = "127.0.0.1"
$env:AIR_QUALITY_DB_PORT = "5432"
$env:AIR_QUALITY_DB_NAME = "air_quality_final"
$env:AIR_QUALITY_DB_USER = "<your-postgresql-role>"
$env:AIR_QUALITY_DB_PASSWORD = "<your-password>"
```

These are session environment variables; they are not saved into the project. Do not put real passwords in source files or screenshots.

Install the Step 3 dependencies from the project root:

```powershell
python -m pip install -r .\Step_3_Automated_Ingestion\requirements_step3.txt
```

The database server must already be running and reachable from the Python process. pgAdmin is a database administration client; it is not itself the PostgreSQL server.

## 3. Main integrated run

The integrated pipeline is the main Step 3 workflow. It performs source registration, fresh Sensor.Community V1/V2 collection, German sensor-data ingestion, and Open-Meteo weather ingestion.

From the project root, run one complete cycle:

```powershell
python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py
```

To repeat the integrated pipeline hourly using Python:

```powershell
python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py --hourly
```

The Python process and PostgreSQL server must remain running. The `--hourly` option waits until the next hourly cycle; if a cycle takes longer than one hour, the next cycle starts immediately after the previous cycle finishes.

### Limited test mode

```powershell
python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py --test
```

This mode uses the existing latest V1/V2 raw snapshots and limits sensor ingestion to 20 German records per source. **It is not a dry run:** it registers sources, writes sensor records to PostgreSQL, and still requests and inserts the Open-Meteo forecast. Use it only with the intended test/working database.

## 4. Docker Compose automated workflow

The supplied root `Dockerfile` runs `src/scheduled_ingestion.py`. This script launches the integrated Step 3 pipeline immediately when the container starts, then waits 3,600 seconds after each cycle before starting the next cycle.

The root `compose.yaml` configures the container to:
- Build the image from the supplied `Dockerfile`.
- Connect to PostgreSQL running on the host machine through `host.docker.internal:5432`.
- Use database name `air_quality_final` and database role `postgres`.
- Read the database password from the `AIR_QUALITY_DB_PASSWORD` environment variable; the password is intentionally not included in the package.
- Persist the project's `data` directory and Step 3 reports through host volume mounts.
- Use `restart: unless-stopped` so Docker can restart the container after a Docker/host restart, provided Docker Desktop is configured to start and the container was not manually stopped.

### First-time Docker setup on Windows

1. Install PostgreSQL 18 and ensure its database service is running.
2. Restore the supplied database backup as described in `TEAM_HANDOVER_README.txt`.
3. Install and start Docker Desktop.
4. Open PowerShell in the project root folder.
5. Set the password for the PostgreSQL `postgres` role in the current PowerShell session:

```powershell
$env:AIR_QUALITY_DB_PASSWORD = "YOUR_POSTGRES_PASSWORD"
```

6. Build and start the scheduled pipeline:

```powershell
docker compose up --build -d
```

7. Check the container status:

```powershell
docker compose ps
```

8. Follow the pipeline output:

```powershell
docker compose logs -f
```

To stop the scheduled pipeline:

```powershell
docker compose down
```

The password environment variable must be set again in a new PowerShell session before starting the Compose project if it is not otherwise configured in the environment.

**Runtime behavior:** the scheduled collection continues while the Docker container is running and the host computer, Docker Desktop, and PostgreSQL server remain available. If the computer is shut down or enters sleep, scheduled collection pauses. `restart: unless-stopped` does not make the pipeline run while the computer is powered off or asleep.

### Local Python alternative

Instead of Docker Compose, the integrated pipeline can be run directly with Python by installing `Step_3_Automated_Ingestion/requirements_step3.txt`, setting the database environment variables described in Section 2, and using the Python commands in Section 3. The Python process must remain running when using `--hourly`.

## 5. Implementation files

| File | Purpose |
|---|---|
| `db_config.py` | Shared PostgreSQL connection configuration. |
| `step3_register_sources.py` | Registers V1, V2, and Open-Meteo source names. |
| `test_db_connection.py` | Checks database connectivity and lists public tables. |
| `inspect_source_samples.py` | Displays a sample from the latest V1 and V2 snapshots. |
| `step3_compare_duplicates.py` | Displays the first differing V2 duplicate record pair. |
| `step3_audit_duplicates.py` | Classifies V2 duplicate-ID groups for preliminary review. |
| `step3_test_insert_one_reading.py` | Inserts one selected V1 PM reading as a database test. This writes to the database. |
| `step3_ingest_sensor_community.py` | Loads German V1/V2 records and measurements. |
| `step3_ingest_open_meteo.py` | Collects and inserts hourly Open-Meteo weather data. |
| `step3_automated_pipeline.py` | Orchestrates source registration, collection, and both ingestion stages. |

## 6. Data handling and validation

Sensor ingestion:
- The Step 1 collector first saves API responses to temporary `.json.partial` files and publishes the final `.json` files only after writing is complete.
- By default, Step 3 processes the latest V1 and V2 JSON snapshots. Invalid or unreadable JSON files are skipped with a warning and counted as errors, causing a non-zero exit status. The script does not automatically fall back to older snapshots. Files ending in `.json.incomplete` are excluded from ingestion.
- Filters records using the source `country` field (`DE`).
- Checks for missing or placeholder `(0, 0)` coordinates.
- Normalizes timezone-aware Sensor.Community timestamps to UTC and stores them as timezone-naive values in the `TIMESTAMP` column.
- Uses parameterized SQL and database uniqueness constraints to avoid duplicate observations and measurements.
- Does not overwrite an existing conflicting measurement; it records the conflict in the JSON issue report.
- Processes each record in its own transaction so a failed record does not roll back the entire snapshot.

Open-Meteo ingestion:
- Requests hourly `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m`, and `surface_pressure` for one reference point (48.53, 9.20) in Germany.
- Requests UTC timestamps and stores them as timezone-naive values under the same UTC convention.
- Preserves the API response before attempting the database insert.
- Uses `ON CONFLICT DO NOTHING`; a previously stored timestamp is not refreshed by a later forecast response.
- The API's default `wind_speed_10m` unit is km/h. The stored `wind_speed_10m` values therefore use km/h unless the request is explicitly changed. See the [Open-Meteo API documentation](https://open-meteo.com/en/docs).

The weather point is a single reference location, not a weather observation matched individually to every sensor. Historical weather backfill and spatial/temporal matching are outside the current Step 3 implementation.

## 7. Existing data and report inventory

The handover contains 11 Sensor.Community V1 raw snapshots, 10 valid Sensor.Community V2 raw snapshots, 11 Open-Meteo raw snapshots, and 15 JSON ingestion reports. One additional incomplete V2 file (`sensor_community_v2_20261130_164311.json.incomplete`) is retained for documentation purposes but excluded from ingestion. The raw sensor snapshots contain global API responses; Germany filtering is applied during ingestion.

The latest supplied ingestion report (`step3_ingestion_report_20261130_154233_742616.json`) records:

| Metric | V1 | V2 |
|---|---:|---:|
| German records processed | 14,996 | 6,854 |
| New observations | 14,974 | 6,819 |
| New measurements | 39,246 | 17,725 |
| Database insertion errors | 0 | 0 |

The report contains 117 data-quality issue entries: 80 invalid measurement values, 34 invalid or placeholder coordinates, and 3 conflicting measurement values. These are issue entries, not necessarily 117 distinct source records. The issues were recorded without overwriting existing conflicting measurements.

These results are taken from the saved ingestion report and do not represent a new live database execution.

Across the supplied reports, counts vary because some runs process a limited sample, some reprocess an existing snapshot, and the full run processes the latest snapshot. A repeated ingestion report with zero new observations is expected when the same records have already been inserted.

## 8. Database backup and evidence

The Step 3 folder includes `database_backup/air_quality_final_latest.dump` in PostgreSQL custom format. The original handover evidence documents that `pg_restore -l` listed its contents. The user subsequently confirmed a restore into the working database `air_quality_final`; that machine-side restore is not a test performed by this review environment.

Screenshots are stored under `evidence/`. The raw JSON snapshots, reports, and database backup are retained as project handover artifacts. No database password is included.

## 9. Known limitations and next-stage work

- Sensor.Community snapshots expose a recent time window; collecting once per hour can miss measurements between polls.
- The current Open-Meteo process requests a one-day forecast for one reference point. It does not perform historical weather backfill or sensor-level matching.
- Existing weather rows are not updated on conflict, so a later forecast revision for the same timestamp is skipped.
- No automatic retry/backoff policy is implemented for transient API failures.
- Duplicate audit scripts are exploratory utilities, not a complete cross-source deduplication or data-quality framework.
- Full historical backfill and Step 4 validation/analysis remain separate tasks.
- The ingestion console summary uses the label `Insertion errors`, but its error counter also includes invalid-file reading and formatting errors. Warning messages should be checked to identify the actual cause.

## 10. Verification status

The source project includes screenshots and JSON reports documenting prior successful API collection, Docker volume persistence, source registration, database ingestion, source consistency, Open-Meteo ingestion, and backup listing. These are historical project evidence and are not equivalent to rerunning those tests in this review environment.

Live integration testing was successfully completed on December 1, 2026, using PostgreSQL 18 and Docker.

The tests confirmed successful database restoration (6 tables and 8 foreign keys), live API collection, sensor and weather ingestion, and zero database insertion errors. No `source_id` mismatches were detected.

The Docker image built successfully, and the scheduler automatically completed its first full pipeline cycle. The run recorded 134 data-quality issues without insertion errors.

**Final status:** End-to-end integration testing PASSED. The second scheduled hourly cycle and Docker Compose startup were not tested.
