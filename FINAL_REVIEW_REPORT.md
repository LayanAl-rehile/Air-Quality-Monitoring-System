# Final Technical Review Report — Steps 1, 2, and 3

**Project:** Air Quality Monitoring, Analysis, and IoT Sensor Data Validation System  
**Review scope:** Step 1 collection, Step 2 PostgreSQL schema, Step 3 automated ingestion, handover artifacts, and integrated execution  
**Review date:** 30 November 2026

## 1. Executive summary

The project has a coherent three-step structure: Step 1 collects and preserves Sensor.Community raw snapshots; Step 2 defines six related PostgreSQL tables; Step 3 loads Germany-scoped sensor data and a reference weather series into those tables.

The supplied schema, ingestion SQL, source names, and six-table relationships are aligned. The review identified several operational weaknesses that could cause an automated run to fail or report success incorrectly. These were corrected in the working copy without changing the database schema, existing data, raw snapshots, or dashboard.

The final integrated entry point is `Step_3_Automated_Ingestion/step3_automated_pipeline.py`. It now registers sources before ingestion, collects V1/V2 snapshots, ingests sensor data, and then collects and inserts Open-Meteo weather data. A single-cycle run is the recommended first execution on the user's machine.

## 2. Project structure and compatibility findings

### Step 1 — collection

- `src/ingest_sensor_data.py` retrieves V1 and V2 JSON snapshots and saves the original responses under `data/raw`.
- `src/scheduled_ingestion.py` runs the collector immediately and then repeats hourly.
- The root Dockerfile runs `src/scheduled_ingestion.py`, which launches the integrated Step 3 pipeline immediately and repeats it on an hourly schedule. Docker Compose connects the container to PostgreSQL on the host machine and persists the data and report directories through volume mounts.
- Docker raw-data persistence depends on mounting the host `data/raw` directory into `/app/data/raw`. The Step 3 README now includes an explicit volume-mounted run command and warns against running the standalone collector simultaneously with the integrated pipeline unless duplicate polling is intended.
- The project includes a root `compose.yaml` file that configures the pipeline container, connects it to the PostgreSQL database running on the host machine, and mounts the data and reports directories for persistent storage. PostgreSQL must be running separately because Docker Compose does not create the database service.

### Step 2 — database

The SQL schema defines six tables: `data_sources`, `locations`, `sensors`, `observations`, `measurements`, and `weather_observations`. The ERD expresses the eight foreign-key relationships represented in the schema.

The original Step 2 documentation named the development database `air_quality_db`; the working restored database used for the handover is `air_quality_final`. The database name is now configurable. The schema itself was not modified.

The user previously verified the restored database in pgAdmin, including the six tables, seven foreign keys, and 38 constraints. This is user-side evidence from the earlier project session, not a live database inspection performed by this review process.

### Step 3 — ingestion and orchestration

- The shared connection configuration now points by default to `air_quality_final` and requires explicit `AIR_QUALITY_DB_USER` and `AIR_QUALITY_DB_PASSWORD` values.
- Source registration is now part of every integrated pipeline cycle and is safe to repeat because inserts use `ON CONFLICT (source_name) DO NOTHING`.
- Sensor ingestion processes the latest snapshot per API version by default; `--all` processes all saved snapshots.
- Per-record database transactions allow an individual failed record to be reported without rolling back unrelated records.
- Database insertion failures now cause a non-zero process exit after the JSON report is saved. Data-quality findings such as invalid values and placeholder coordinates remain reportable issues rather than being mislabeled as database insertion failures.
- A missing required V1 or V2 snapshot now fails clearly instead of silently skipping that source.
- The `--test` option is a limited write test, not a dry run: it uses existing snapshots, limits sensor ingestion to 20 German records per source, registers sources, and still fetches/inserts weather data.

## 3. Data inventory and supplied evidence

The handover contains:

- 11 Sensor.Community V1 raw snapshots.
- 10 valid Sensor.Community V2 raw snapshots, plus 1 isolated incomplete file (`sensor_community_v2_20261130_164311.json.incomplete`).
- 11 Open-Meteo raw snapshots.
- 15 Step 3 JSON ingestion reports.
- 4 Step 3 evidence screenshots.
- 2 Step 2 database evidence screenshots plus supporting project evidence.
- PostgreSQL custom-format backup: `Step_3_Automated_Ingestion/database_backup/air_quality_final_latest.dump`.

Across the 21 valid sensor snapshots, the archive contains 431,205 V1 record entries and 176,344 V2 record entries. These totals include overlapping snapshots and do not represent unique observations. The incomplete V2 file is excluded.

The latest supplied sensor ingestion report is `step3_ingestion_report_20261130_154233_742616.json`:

| Metric | V1 | V2 |
|---|---:|---:|
| German records processed | 14,996 | 6,854 |
| New observations | 14,974 | 6,819 |
| New measurements | 39,246 | 17,725 |
| Database insertion errors | 0 | 0 |

The report contains 117 data-quality issue entries: 80 invalid measurement values, 34 invalid or placeholder coordinates, and 3 conflicting measurement values. These issue entries do not necessarily represent 117 distinct records.

These results come from the existing ingestion report, not from a new live database execution.

The supplied PostgreSQL backup is recognized by its file signature as a PostgreSQL custom-format dump. The supplied Step 3 README records historical success evidence for API collection, database ingestion, source consistency, Open-Meteo ingestion, and backup listing. Such screenshots and JSON reports are preserved as evidence; they do not prove that the same operations were rerun during this review.

## 4. Changes made

1. Centralized database settings in `db_config.py` and updated the five Step 3 database scripts to use it.
2. Added source registration as the first step in the integrated pipeline.
3. Corrected exit-status behavior for source registration and the database connection test.
4. Made sensor ingestion return a failing exit status when database insertion errors occur, while retaining its issue report.
5. Made missing required V1/V2 raw snapshots an explicit failure.
6. Updated Step 2/Step 3 documentation and corrected the Step 2 manifest filename.
7. Documented the limited test mode as a database-writing test, not a dry run.
8. Documented the Open-Meteo wind-speed unit: the API default for `wind_speed_10m` is km/h unless another unit is requested. The current ingestion request does not override that default.
9. Improved raw JSON persistence by writing API responses to temporary `.json.partial` files and publishing the final `.json` files only after successful completion.
10. Improved Sensor.Community ingestion error handling by catching invalid JSON and file-reading errors, recording the failures, and skipping unreadable files.

No schema migration, live database mutation, raw-data rewrite, or dashboard change was made.

## 5. Tests performed in this review environment
The following results reflect the earlier offline review. Subsequent live PostgreSQL and Docker integration tests were successfully completed on December 1, 2026, as documented below.
| Check | Result | Notes |
|---|---|---|
| Python syntax | PASS | All 23 Python files parsed successfully. |
| JSON validity | PASS | All 47 active raw/report JSON files parsed successfully (32 raw snapshots and 15 reports). The isolated incomplete V2 file is excluded. |
| Raw snapshot structure | PASS | All 21 valid sensor snapshots parsed; their records were objects containing the expected top-level keys. |
| DB configuration | PASS | Required variables, defaults, overrides, and invalid port handling tested. |
| Pipeline ordering | PASS | Mocked normal and limited test modes; source registration precedes ingestion. |
| Failure exit status | PASS | Simulated PostgreSQL failures for source registration and DB connection test returned exit code 1. |
| Live PostgreSQL connection | NOT RUN | `psycopg` is not installed in the review runtime and the user's database is not accessible from here. |
| Docker image build/run | NOT RUN | Docker CLI is not available in the review runtime. |
| Backup listing/restore | NOT RUN HERE | `pg_restore` is not available in the review runtime. The handover includes historical backup-listing evidence; the user previously confirmed a restore on their machine. |
| End-to-end live pipeline | NOT RUN | Requires the user's PostgreSQL service, role/password, network access, and live API calls. |

### Live Integration Testing — December 1, 2026

The complete Steps 1–3 pipeline was successfully tested on the team's machine using Docker and PostgreSQL 18.

**Verified results:**
- PostgreSQL backup restored successfully: 6 tables and 8 foreign keys.
- Live Sensor.Community V1 and V2 collection succeeded.
- Sensor observations and measurements were inserted successfully.
- Open-Meteo collection and database ingestion succeeded.
- Database insertion errors: 0.
- Source ID mismatches: 0.
- Docker image built successfully.
- The integrated pipeline completed successfully inside Docker.
- The Docker scheduler automatically started and completed its first full pipeline cycle.

The scheduled run recorded 134 data-quality issues without database insertion errors.

**Final status:** End-to-end integration testing PASSED. The scheduler's second hourly cycle was not tested.

## 6. Remaining limitations (not release blockers for Steps 1–3)

- Sensor.Community snapshots cover a recent window; hourly polling can miss records between polls.
- Open-Meteo currently uses one German reference point (48.53, 9.20), not a separate weather point for each sensor.
- The weather request is a one-day forecast; it is not a historical weather backfill.
- Existing weather timestamps are skipped on conflict rather than updated when a forecast changes.
- Open-Meteo wind speed is stored in km/h under the current default request settings.
- Automatic retries/backoff are not implemented for transient API failures.
- Duplicate audit utilities are preliminary analysis tools, not a complete cross-source deduplication framework.
- Full historical backfill, data cleaning, validation, and analysis remain Step 4/next-stage work.

## 7. First-run checklist on the user's machine

1. Confirm the PostgreSQL server is running and the restored target database is `air_quality_final`.
2. In pgAdmin, run `SELECT current_user;` and use the returned role as `AIR_QUALITY_DB_USER`.
3. Set `AIR_QUALITY_DB_HOST`, `AIR_QUALITY_DB_PORT`, `AIR_QUALITY_DB_NAME`, `AIR_QUALITY_DB_USER`, and `AIR_QUALITY_DB_PASSWORD` in the same PowerShell session used to run Python.
4. Install dependencies from `Step_3_Automated_Ingestion/requirements_step3.txt`.
5. Run the integrated pipeline once (without `--hourly`).
6. Verify the three source names, new raw V1/V2 files, latest JSON ingestion report, and weather rows in pgAdmin.
7. Only after the single cycle succeeds, decide whether to start `--hourly`.

Do not run a live ingestion test against the old `air_quality_db` unless that is intentionally the target. Do not delete or overwrite the existing database during this procedure.

## 8. Final review conclusion
The Steps 1–3 pipeline successfully passed live end-to-end integration testing using PostgreSQL 18 and Docker on December 1, 2026.

Live API collection, database ingestion, source consistency, and the first automated Docker pipeline cycle were verified successfully, with zero database insertion errors.

The second scheduled hourly cycle was not tested. No critical issues preventing the tested workflow from operating were identified.
