# Air Quality Monitoring, Analysis, and IoT Sensor Data Validation System

## Project overview
This project collects public air-quality measurements from Sensor.Community V1/V2, stores Germany-scoped sensor observations in PostgreSQL, ingests reference weather data from Open-Meteo, transforms raw snapshots into a traceable CSV dataset, and presents database-backed results through a Streamlit dashboard.

## Components
1. **Step 1 — Data Collection:** saves original Sensor.Community V1/V2 API responses and Open-Meteo responses as raw JSON snapshots (see `docs/source_documentation.md`).
2. **Step 2 — Database:** PostgreSQL schema with six related tables and eight foreign keys (`Step_2_Database/`).
3. **Step 3 — Automated Ingestion:** registers sources, collects Sensor.Community data, ingests Germany-scoped observations, collects the reference-point Open-Meteo forecast, and collects location-specific Open-Meteo Historical Forecast (ICON-D2) weather for sensor locations. A shared persistent API budget ledger (`data/runtime/open_meteo_budget.sqlite3`) limits Open-Meteo usage, and `step3_replay_historical_weather.py` can restore weather rows from saved responses without API calls.
4. **Step 4 — Transformation and Validation:** flattens raw sensor snapshots, preserves provenance, validates with Pandera, flags records for review, creates a PM review queue, and produces a database quality report.
5. **Step 5 — Data Serving:** Streamlit dashboard with date/time, source, and pollutant filters, PM10/PM2.5 statistics and time series, and a Weather & Air Quality Comparison section that joins PM readings with historical weather for the same location and hour.

## Current packaged snapshot (9 December 2026)
Raw JSON snapshots in `data/raw/`:
- Sensor.Community V1: 28 files.
- Sensor.Community V2: 27 files.
- Open-Meteo reference-point forecast: 33 files.
- Open-Meteo Historical Forecast batches: 345 files in `data/raw/open_meteo_historical/`.

Step 3 ingestion reports: 41 JSON files in `Step_3_Automated_Ingestion/reports/`.

Latest database backup: `database_backups/air_quality_final_after_step3_20261209_145816.dump` (created from `air_quality_final` after three automated Docker cycles on 9 December 2026):

| Table | Rows |
|---|---:|
| `data_sources` | 4 |
| `locations` | 4,208 |
| `sensors` | 14,663 |
| `observations` | 424,738 |
| `measurements` | 1,109,832 |
| `weather_observations` | 1,509,528 |

The weather table contains 1,509,456 location-specific historical rows (source `Open-Meteo Historical Weather`, 4,206 locations, 24 November – 8 December 2026) and 72 reference-point forecast rows (source `Open-Meteo Weather`, 3 – 9 December 2026).

Latest Step 4 output (55 raw sensor snapshots):
- Transformed measurement rows: **1,562,156**
- Rows marked `valid`: **1,554,038**
- Rows marked `needs_review`: **8,118**
- PM review-queue rows: **3,720**

Unit tests: Step 3 11 tests, Step 4 71 tests (82 in total), plus 4 Step 1 collector retry tests in `src/test_ingest_sensor_data.py` (86 in total; all passed on 11 December 2026).

See `Step_3_Automated_Ingestion/README_Step_3.md` for the verified automated execution, and `FINAL_REVIEW_REPORT.md` for the overall review and known limitations.

## Quick start — Windows

### 1. Requirements
- Windows 10/11
- Python 3.13
- PostgreSQL 18
- Docker Desktop (for the scheduled ingestion container)
- PowerShell

### 2. Restore the supplied database
The current backup is:
`database_backups/air_quality_final_after_step3_20261209_145816.dump`

Create an **empty** PostgreSQL database named `air_quality_final` in pgAdmin. Do not drop or overwrite an existing database. Then restore the custom-format dump:

```powershell
$pgRestore = "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe"
$env:PGPASSWORD = Read-Host "PostgreSQL password" -MaskInput
try {
    & $pgRestore --host=127.0.0.1 --port=5432 --username=postgres `
        --dbname=air_quality_final --no-owner --no-privileges `
        ".\database_backups\air_quality_final_after_step3_20261209_145816.dump"
    if ($LASTEXITCODE -ne 0) { throw "Database restore failed." }
}
finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
}
```

The dump was created from the `air_quality_final` database and should be restored into a new database named `air_quality_final`, matching the supplied application and Compose defaults. The archive listing was validated with `pg_restore --list`; a full restore test into a separate database was performed on 11 December 2026 (PostgreSQL 19.0), and all six tables restored with the documented row counts. Use this backup (not an older one): the dashboard's weather comparison needs the `Open-Meteo Historical Weather` rows that it contains.

### 3. Configure the local Python connection
Set variables in the same PowerShell session used to run the application:

```powershell
$env:AIR_QUALITY_DB_HOST = "127.0.0.1"
$env:AIR_QUALITY_DB_PORT = "5432"
$env:AIR_QUALITY_DB_NAME = "air_quality_final"
$env:AIR_QUALITY_DB_USER = "postgres"
$env:AIR_QUALITY_DB_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
```

Install dependencies:

```powershell
python -m pip install -r .\requirements.txt
python -m pip install -r .\Step_5_Data_Serving\requirements.txt
```

### 4. Start the dashboard
```powershell
python -m streamlit run .\Step_5_Data_Serving\app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). The dashboard connects to PostgreSQL; it does not start the ingestion scheduler.

### 5. Run one ingestion cycle (optional)
This makes live API requests and writes newly collected data to PostgreSQL:

```powershell
python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py
```

### 6. Start the hourly Docker scheduler (optional)
Set the variables required by Compose, then start the service:

```powershell
$env:AIR_QUALITY_DB_USER = "postgres"
$env:AIR_QUALITY_DB_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
docker compose up --build -d
docker compose logs -f
```

The scheduler runs a pipeline cycle immediately and targets a 3,600-second start-to-start interval. If a cycle takes longer than the interval, the next cycle starts after the previous cycle finishes. Stop the scheduler with:

```powershell
docker compose down
```

PostgreSQL runs as a separate Windows service and is not stopped by `docker compose down`.

### 7. Run Step 4 manually
Step 4 is intentionally not part of the hourly scheduler:

```powershell
python .\Step_4_Data_Transformation\scripts\transform_sensor_data.py
python .\Step_4_Data_Transformation\scripts\validate_data_quality.py
```

`update_historical_data.py` is a database-writing historical backfill utility. Run it only when a historical backfill is specifically required, and take a database backup first.

## Security
- No real database password or populated `.env` file is included.
- Copy `.env.example` to `.env` only if you want local environment-file configuration, then fill in the password locally.
- Never include a populated `.env`, password, token, or private key in a shared ZIP or screenshot.
