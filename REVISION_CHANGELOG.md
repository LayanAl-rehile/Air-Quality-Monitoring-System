# Release Changelog

## Final consistency update — 12 December 2026
- Pinned the dependencies: root `requirements.txt` (added `psycopg2-binary==2.9.13` and `pandas==3.1.2`; removed the unused `pytest`) and `Step_5_Data_Serving/requirements.txt` (`streamlit==1.68.0`, `plotly==7.2.0`, `pandas==3.1.2`, `psycopg[binary]==3.3.9`).
- Fixed the Docker base image to `python:3.13.18-slim`.
- Recorded the full restore test of the final backup (11 December 2026, PostgreSQL 19.0; all six tables restored with the documented row counts) in the documentation.
- Added `docs/report_evidence/`, which holds the verification queries and outputs used to verify the results in the final report.
- Documented the 4 Step 1 collector retry tests alongside the 82 Step 3/Step 4 tests (86 in total).
- No source code, schema, raw data, processed data or database backup was changed.

## Documentation alignment — 11 December 2026
- Updated all root and Step documentation to the final 9 December 2026 snapshot.
- Kept only the latest backup: `database_backups/air_quality_final_after_step3_20261209_145816.dump`. Removed `air_quality_final_20261208.dump`, `air_quality_before_weather_replay_20261209_112237.dump` and an empty failed dump.
- Removed the populated `.env` file and added `.env.example` (no password).
- Removed the duplicate `data/processed_backup_old/` folder and Python cache folders.
- Renamed `Step_2_Database COPY` to `Step_2_Database`.
- Moved `source_documentation.md` to `docs/` and removed the duplicate `environment_setup.md` copy.
- Reran the Step 4 database quality report and CSV/PostgreSQL comparison against the final `air_quality_final` database (read-only) and updated `README_Step_4.md` Sections 5–6 and `data_quality_report.json`.
- No source code, schema, raw data or processed data was changed.

## Final work — 9 December 2026
- Added location-specific weather from the Open-Meteo Historical Forecast API (ICON-D2) for German sensor locations (`step3_ingest_historical_weather_by_location.py`), registered as the fourth source `Open-Meteo Historical Weather`.
- Added the shared persistent Open-Meteo API budget ledger (`open_meteo_rate_limit.py`, `data/runtime/open_meteo_budget.sqlite3`) with retry/backoff and budget unit tests.
- Added offline historical weather replay from saved responses (`step3_replay_historical_weather.py`).
- The automated pipeline now runs five tasks: register sources, collect sensor snapshots, load sensors, reference forecast, historical weather for the latest completed day.
- Ran three consecutive automated Docker cycles (09:34, 10:34, 11:34 UTC) with zero insertion errors.
- Created the final backup `air_quality_final_after_step3_20261209_145816.dump` (4 sources, 4,208 locations, 14,663 sensors, 424,738 observations, 1,109,832 measurements, 1,509,528 weather observations).
- Step 4 re-transformed 55 raw sensor snapshots: 1,562,156 rows, 8,118 needs_review, 3,720 PM review rows.
- Dashboard: added the Weather & Air Quality Comparison section (PM joined with historical weather by location and hour).
- Unit tests: Step 3 11, Step 4 71 (82 in total).

## Earlier release — 8 December 2026 (superseded; counts below refer to the old `air_quality_final_acceptance` snapshot)

## Final package alignment
- Updated the root README and team handover instructions for the current Windows/PostgreSQL/Docker/Streamlit setup.
- Aligned the recommended restore database name (`air_quality_final`) with `db_config.py`, the dashboard connection default, and `compose.yaml`.
- Added a Step 5 dashboard README.
- Updated Step 2, Step 3, Step 4, and source documentation with the final inventory, counts, test results, and limitations.
- Removed stale historical review notes and a stale historical-update report that predated the final live ingestion.
- Removed the incomplete V2 `.json.incomplete` file from the release package.
- Removed superseded processed CSV backups and obsolete database dumps.
- Consolidated the database backup to `database_backups/air_quality_final_20261208.dump`.

## Verified final snapshot
- Raw JSON snapshots: 22 V1, 21 V2, 25 Open-Meteo (68 valid JSON files).
- Latest live Step 3 cycle: 55,539 new measurements, 21,242 new observations, 0 database insertion errors.
- Database: 467,388 observations, 1,221,357 measurements, 14,639 sensors, 4,204 locations.
- Step 4: 1,224,839 transformed rows; 1,218,342 valid; 6,497 marked for review; 2,960 PM rows in the review queue.
- Exact CSV/PostgreSQL identity reconciliation: 1,221,357 unique identities on each side; no missing identities or non-conflicting value mismatches.
- Weather database: 48 rows, one reference location, no null values in the four requested weather fields, no duplicate weather keys.
- Unit tests: Step 3 5/5; Step 4 52/52.
- Python syntax: 34/34 files passed.

## Implementation behavior retained
- Sensor.Community V1/V2 collection and Germany scope.
- Parameterized PostgreSQL operations and per-record transaction handling.
- Conflict-preserving sensor/observation/measurement ingestion.
- Bounded HTTP retries with exponential backoff for transient GET failures.
- Conditional Open-Meteo upsert: changed values update; unchanged values are left untouched.
- One-hour default scheduler interval (`AIR_QUALITY_INTERVAL_SECONDS=3600`).
- Step 4 remains a separate manual stage, not part of the hourly scheduler.
- Dashboard keeps PM10 and PM2.5 statistics separate and displays missing time buckets as gaps.

## Known limitations
- Hourly polling can miss records from Sensor.Community's recent five-minute API window.
- Open-Meteo uses one reference point and is not joined to individual sensor locations.
- Weather history is partial, not a complete backfill.
- PM values outside the 0–1000 review range and conflicting identities are flagged for review; they are not silently discarded.
- The final dump archive listing was validated, but a restore into a separate disposable database was not performed in this review.
