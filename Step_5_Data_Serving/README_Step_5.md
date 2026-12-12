# Step 5 — Data Serving and Streamlit Dashboard

## 1. Purpose
The Streamlit dashboard reads the PostgreSQL database and presents database overview, air-quality analysis, ingestion/storage information, and data-quality checks.

The dashboard runs locally with Python. The root Docker Compose service is the scheduled ingestion worker; it does not run Streamlit.

## 2. Requirements
Install the project database/API dependencies and the dashboard dependencies from the project root:

```powershell
python -m pip install -r .\requirements.txt
python -m pip install -r .\Step_5_Data_Serving\requirements.txt
```

## 3. Database configuration
The dashboard uses `db_connection.py`.

Set the environment variables in the same PowerShell session:

```powershell
$env:AIR_QUALITY_DB_HOST = "127.0.0.1"
$env:AIR_QUALITY_DB_PORT = "5432"
$env:AIR_QUALITY_DB_NAME = "air_quality_final"
$env:AIR_QUALITY_DB_USER = "postgres"
$env:AIR_QUALITY_DB_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
```

The PostgreSQL service must be running and the `air_quality_final` database, restored from `database_backups/air_quality_final_after_step3_20261209_145816.dump`, must be accessible. Use this backup: the weather comparison needs its `Open-Meteo Historical Weather` rows.

## 4. Start the dashboard
From the project root:

```powershell
python -m streamlit run .\Step_5_Data_Serving\app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`).

## 5. Dashboard functions
- Manual refresh of database-backed data.
- Date/time range selection with minute-level selection.
- Sensor.Community V1, V2, or all-source filtering.
- PM10 (`P1`) and PM2.5 (`P2`) filtering.
- Separate PM10 and PM2.5 statistics; the two pollutant averages are not combined.
- Time-series visualization with 15-minute or hourly aggregation, depending on the selected range.
- Missing time intervals remain visible as gaps.
- Database overview, ingestion report information, and data-quality checks.
- **Weather & Air Quality Comparison:** hourly PM readings are matched with Open-Meteo Historical Forecast weather for the same location and hour. The section shows matched hours, locations and PM records, an hourly pollution trend for the selected pollutant, and an hourly trend for a selected weather variable (temperature, relative humidity, wind speed or surface pressure), a table of descriptive Pearson correlations between PM10/PM2.5 and each weather variable (shown only when at least 30 matched location-hour pairs exist; correlation is not causation), and an expandable view of the matched records. Weather values are model-derived, not measured by the air-quality sensors. Records outside the historical weather area (Germany, latitude 47–56, longitude 5–16) or period have no match.

The dashboard stores timestamps using the project's UTC convention. When comparing a filter selection with raw database timestamps, use UTC consistently.

## 6. Live verification evidence
Verified on 9 December 2026 against `air_quality_final` during the Step 3 automated cycles (evidence `10a`–`10f` in `Step_3_Automated_Ingestion/evidence/`):
- The database overview showed the new counts after an automated ingestion cycle, and newer data appeared after a manual refresh without restarting Streamlit.
- Filtered air-quality analysis rendered statistics and charts.
- The Weather & Air Quality Comparison rendered matched PM and weather trends and a PM/weather correlation view.
- For V1 on 8 December, 15,572 of 15,576 filtered PM records matched historical weather; the four unmatched records were outside the historical weather bounds.

An earlier check on 8 December 2026 (older database snapshot) also confirmed V1 + PM10 and V2 + PM2.5 filtering, same-minute and short-range date filtering, and that selected filters stayed in place after a manual refresh.

## 7. Notes
- A PM value outside the 0–1000 review range is flagged for investigation; it is not automatically proof of sensor failure.
- Cross-source overlaps are disclosed rather than automatically deduplicated.
- The dashboard requires a reachable PostgreSQL database; it does not start PostgreSQL or the ingestion scheduler.
