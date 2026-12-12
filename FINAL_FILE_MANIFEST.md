# Final File Manifest

Package snapshot: 9 December 2026 (final version after the Step 3 automated cycles).

## Current snapshot
- 28 Sensor.Community V1 JSON snapshots (`data/raw/`).
- 27 Sensor.Community V2 JSON snapshots (`data/raw/`).
- 33 Open-Meteo reference-point forecast JSON snapshots (`data/raw/`).
- 345 Open-Meteo Historical Forecast batch responses (`data/raw/open_meteo_historical/`).
- 41 Step 3 JSON ingestion reports.
- 1 Step 4 PostgreSQL data-quality report.
- 1 PostgreSQL custom-format backup (the latest).
- 1 Open-Meteo API budget ledger (`data/runtime/open_meteo_budget.sqlite3`).

## Key artifacts
| File | Description |
|---|---|
| `database_backups/air_quality_final_after_step3_20261209_145816.dump` | Final PostgreSQL custom-format backup of `air_quality_final` after three automated Docker cycles; restore into a new `air_quality_final` database. |
| `data/processed/cleaned_sensor_measurements.csv` | Complete transformed measurement output (1,562,156 rows). |
| `data/processed/quarantined_pm_measurements.csv` | PM values outside the review range (3,720 rows). |
| `Step_4_Data_Transformation/reports/data_quality_report.json` | Database quality report generated on 11 December 2026 against the final `air_quality_final` database. |
| `Step_3_Automated_Ingestion/reports/step3_ingestion_report_20261209_113630_183529.json` | Latest integrated ingestion report (third automated cycle). |
| `Step_3_Automated_Ingestion/evidence/` | Step 3 screenshots and full scheduler logs. |
| `Step_2_Database/database/schema.sql` | Canonical six-table schema. |
| `docs/source_documentation.md` | Data source documentation (Step 1). |
| `docs/report_evidence/` | Verification queries, scripts and outputs used to verify the results in the final report, including the full backup restore test. |
| `.env.example` | Template for local configuration (no password). |

## SHA-256 checksums

- `database_backups/air_quality_final_after_step3_20261209_145816.dump`: `7c341ac169880e51b4eab83e2e0418e9601cdc7eaa2c1413565f65958f903fd4`
- `data/processed/cleaned_sensor_measurements.csv`: `efb59dc09a224593b6183d6efd21c8c9b8f5b92b3a7ea19337fff27983ad7e21`
- `data/processed/quarantined_pm_measurements.csv`: `1abb6699fa3cd257ac4742a1155d9f04a69ea12d14eb903340fd74c28628263c`
- `Step_4_Data_Transformation/reports/data_quality_report.json`: `dd84bf8d9f69a6b2001670282e842f82cfd601f95b7a0894383c0dfd6a0604da`

## Release cleanup
The release excludes:
- the populated `.env` file (replaced by `.env.example`);
- older database dumps (`air_quality_final_20261208.dump`, `air_quality_before_weather_replay_20261209_112237.dump`) and an empty failed dump (`air_quality_final_after_step3_20261209_145414.dump`);
- the duplicate `data/processed_backup_old/` folder;
- Python cache folders (`__pycache__`, `.pytest_cache`);
- the duplicate `environment_setup.md` copy in `docs/evidence/Old_Evidence/`.

The `Step_2_Database COPY` folder was renamed to `Step_2_Database`, and `source_documentation.md` was moved from `docs/evidence/Old_Evidence/` to `docs/`. The source code, schema, raw snapshots, processed data, and reports are unchanged.
