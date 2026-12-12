AIR QUALITY MONITORING PROJECT — TEAM HANDOVER

This package contains the current source code, valid raw snapshots, transformed CSV outputs, reports, evidence, Docker configuration, and the latest PostgreSQL custom-format backup.

DATABASE BACKUP
- File: database_backups/air_quality_final_after_step3_20261209_145816.dump
- Backup source database: air_quality_final (after three automated Docker cycles, 9 December 2026)
- Recommended restore target: air_quality_final
- PostgreSQL version used for the backup: 18.7
- Contents: 4 data sources, 4,208 locations, 14,663 sensors, 424,738 observations, 1,109,832 measurements, 1,509,528 weather observations.
- The archive listing was checked with pg_restore --list. A full restore test into a separate database was performed on 11 December 2026 (PostgreSQL 19.0); all six tables restored with the documented row counts.
- This is the only backup in the package. The dashboard's weather comparison requires its historical weather rows.

RESTORE ON WINDOWS
1. Install PostgreSQL 18 and start the PostgreSQL Windows service.
2. In pgAdmin, create a new empty database named air_quality_final. Do not drop or overwrite an existing database.
3. Open PowerShell in the project root.
4. Run:

   $pgRestore = "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe"
   $env:PGPASSWORD = Read-Host "PostgreSQL password" -MaskInput
   try {
       & $pgRestore --host=127.0.0.1 --port=5432 --username=postgres --dbname=air_quality_final --no-owner --no-privileges ".\database_backups\air_quality_final_after_step3_20261209_145816.dump"
       if ($LASTEXITCODE -ne 0) { throw "Restore failed." }
   }
   finally {
       Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
   }

LOCAL DASHBOARD
1. Set the database environment variables in PowerShell:
   $env:AIR_QUALITY_DB_HOST = "127.0.0.1"
   $env:AIR_QUALITY_DB_PORT = "5432"
   $env:AIR_QUALITY_DB_NAME = "air_quality_final"
   $env:AIR_QUALITY_DB_USER = "postgres"
   $env:AIR_QUALITY_DB_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
2. Install dependencies:
   python -m pip install -r .\requirements.txt
   python -m pip install -r .\Step_5_Data_Serving\requirements.txt
3. Start Streamlit:
   python -m streamlit run .\Step_5_Data_Serving\app.py

ONE-OFF INGESTION
Run one live pipeline cycle from the project root:
   python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py

HOURLY DOCKER SCHEDULER
Set AIR_QUALITY_DB_USER and AIR_QUALITY_DB_PASSWORD in the current PowerShell session, then run:
   docker compose up --build -d
Check logs:
   docker compose logs -f
Stop the scheduler:
   docker compose down

The Docker scheduler targets a 3,600-second interval. PostgreSQL must remain running on the host. Docker Compose does not create or manage the PostgreSQL Windows service.

STEP 4
Step 4 transformation and database quality validation are separate manual tasks:
   python .\Step_4_Data_Transformation\scripts\transform_sensor_data.py
   python .\Step_4_Data_Transformation\scripts\validate_data_quality.py

The historical database updater writes to PostgreSQL. Use it only for an intentional historical backfill and after creating a fresh backup.

IMPORTANT LIMITATIONS
- Sensor.Community snapshots expose a recent five-minute window, while the configured polling interval is one hour; some readings may be missed between polls.
- Weather comes from two Open-Meteo sources: a reference-point forecast (one point in Germany, 72 rows) and location-specific Historical Forecast (ICON-D2) data for sensor locations (1,509,456 rows, 24 November - 8 December 2026). Historical weather is model-derived, not measured by the air-quality sensors.
- The scheduled historical weather window covers the latest completed UTC day; the current day may not yet have matching historical weather.
- Historical weather covers Germany within latitude 47-56 and longitude 5-16 only.
- PM values outside the configured review range and conflicting snapshot identities are retained/flagged for review rather than silently deleted.
- Open-Meteo requests are limited by a local estimated-cost ledger (data/runtime/open_meteo_budget.sqlite3). Do not delete or reset it.
- No database password or populated .env file is included. Copy .env.example to .env and fill it locally if needed.

See README.md and FINAL_REVIEW_REPORT.md for full details and test results.
