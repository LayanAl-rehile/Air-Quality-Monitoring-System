# Final Review Change Log

This file records the necessary technical changes made to the working copy for the final Steps 1–3 handover. The original ZIP archive was kept unchanged.

## Retained connection-configuration changes

Added `Step_3_Automated_Ingestion/db_config.py` to centralize PostgreSQL host, port, database, user, and password configuration. The default database is `air_quality_final`; the PostgreSQL role and password must be supplied through environment variables. No username or password is hard-coded.

Updated these five Step 3 scripts to use the shared configuration:
- `step3_ingest_sensor_community.py`
- `step3_ingest_open_meteo.py`
- `step3_register_sources.py`
- `step3_test_insert_one_reading.py`
- `test_db_connection.py`

## Additional necessary fixes from the full review

- `step3_automated_pipeline.py`: registers the three required data sources before collection and ingestion; validates all required DB settings through `get_db_config()` before starting; preserves the integrated collection → sensor ingestion → weather ingestion order.
- `step3_register_sources.py`: exits with status 1 on PostgreSQL errors instead of printing an error and appearing successful.
- `test_db_connection.py`: exits with status 1 on PostgreSQL errors instead of printing an error and appearing successful.
- `step3_ingest_sensor_community.py`: exits with status 1 after writing its JSON report if database insertion errors occurred; also fails clearly if a required V1 or V2 raw snapshot is missing. Data-quality issue entries remain reported separately and do not automatically count as database insertion errors.
- `Step_3_Automated_Ingestion/README_Step_3.md`: corrected the integrated run instructions, database environment settings, limited test-mode warning, optional standalone Docker command and volume mount, current report inventory, data-quality counts, UTC timestamp convention, Open-Meteo wind-speed unit, and known limitations.
- `Step_2_Database/Step_2_README.md`: distinguishes the original development database name from the restored working database name and clarifies where the Step 3 backup is stored.
- `Step_2_Database/Step_2_FILE_MANIFEST.txt`: corrected the README filename to match the actual file.
- `docs/source_documentation.md`: clarified that Step 3 currently uses one reference weather point rather than sensor-level matching, and documented the default Open-Meteo wind-speed unit.
- `src/ingest_sensor_data.py`: improved JSON saving by writing to temporary `.json.partial` files before publishing the final files.
- `step3_ingest_sensor_community.py`: added error handling for invalid or unreadable JSON files.
- `Step_2_Database/database/database_erd.md`: updated the ERD to show all 8 foreign-key relationships, including `observations.location_id`.
- Isolated one incomplete V2 snapshot by renaming it to `.json.incomplete`.

## Intentionally unchanged

- Step 2 SQL schema.
- Existing database contents and PostgreSQL backup.
- Existing valid raw JSON data and ingestion reports.
- Dockerfile and scheduling implementation.
- Core duplicate-handling and source_id logic.
- Dashboard and other project files.

## Validation performed in the review environment

- Python syntax parsing for all 23 Python files: passed.
- JSON validation: passed for 32 active raw JSON files and 15 ingestion reports.
- Raw snapshot inventory: 11 V1 files, 10 valid V2 files, 11 Open-Meteo files, and 1 isolated incomplete V2 file. checked in the scan.
- Database configuration validation: missing user, missing password, invalid port, and defaults/overrides: passed.
- Pipeline orchestration tests with mocked collector/subprocess calls: passed for both normal and limited test mode, including source registration first.
- Simulated PostgreSQL failures: source registration and DB connection test both returned non-zero exit status as intended.
- No real PostgreSQL connection, live API call, Docker build, `pg_restore`, or end-to-end pipeline execution was performed in this environment.
- Temporary JSON saving test: passed using simulated API data.
- Alternative valid V2 snapshot: verified with 17,622 records.