# Step 3 — Automated Data Ingestion and Orchestration

## 1. Purpose and data sources
Step 3 periodically retrieves Sensor.Community snapshots, retains raw data, validates and loads Germany-scoped sensor records into the existing PostgreSQL database, and collects hourly meteorological data. Two weather sources are kept separate: reference-point forecasts and location-specific historical forecast model data.

| Source | Endpoint | Scope |
|---|---|---|
| Sensor.Community V1 | `https://data.sensor.community/static/v1/data.json` | Global raw snapshot of recent measurements |
| Sensor.Community V2 | `https://data.sensor.community/static/v2/data.json` | Global raw snapshot of five-minute per-sensor averages |
| Open-Meteo Forecast | `https://api.open-meteo.com/v1/forecast` | Reference location (48.53, 9.20), one UTC forecast day |
| Open-Meteo Historical Forecast | `https://historical-forecast-api.open-meteo.com/v1/forecast` | German sensor locations; ICON-D2; hourly historical forecast data |

Both weather scripts request `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m` (default km/h) and `surface_pressure` in UTC. Historical forecasts are model-derived, not direct sensor measurements. The six-table Step 2 schema is unchanged. Four source records were present in the verified database: Sensor.Community V1, Sensor.Community V2, Open-Meteo Weather, and Open-Meteo Historical Weather (`HISTORICAL_ICON_D2`).

## 2. Setup (Windows PowerShell)
Open the extracted project root in VS Code. PostgreSQL must already be running, with the six-table schema or supplied backup restored to the intended database. Do not overwrite an existing database. Install the root requirements (including `python-dotenv`, which the Step 3 connection module imports):

```powershell
python -m pip install -r .\requirements.txt
$env:AIR_QUALITY_DB_HOST = "127.0.0.1"
$env:AIR_QUALITY_DB_PORT = "5432"
$env:AIR_QUALITY_DB_NAME = "air_quality_final"
$env:AIR_QUALITY_DB_USER = "postgres"
$env:AIR_QUALITY_DB_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
python .\Step_3_Automated_Ingestion\test_db_connection.py
```

Use the actual local database and role if different. Credentials may also be configured locally via `.env`; never share a populated `.env` or screenshot a password. Compose uses `host.docker.internal` to reach host PostgreSQL. Default scheduler interval: `AIR_QUALITY_INTERVAL_SECONDS=3600`.

## 3. Pipeline order and execution
`step3_automated_pipeline.py` executes the following tasks sequentially:
1. Register the three initial source records.
2. Download fresh V1 and V2 snapshots via `src/ingest_sensor_data.py`.
3. Load the latest snapshot per sensor API into PostgreSQL; filter to Germany; validate records and generate a JSON ingestion report.
4. Collect and upsert the reference-point weather forecast.
5. Collect and upsert historical weather for eligible sensor coordinates using `--recent-days 1`. The historical script registers its own separate source.

The orchestrator invokes child scripts using `subprocess.run(..., check=True)`; a failed task stops the current cycle. The scheduler logs the failure and continues to the next scheduled cycle. Earlier committed writes are not rolled back as one global transaction.

```powershell
# One live cycle; writes to DB and raw files. Check API budget first.
python -u .\Step_3_Automated_Ingestion\step3_automated_pipeline.py
```

`--test` is NOT a dry run: it uses existing sensor snapshots (up to 20 processed records per API), registers sources and writes reference forecast rows; the historical task uses `--dry-run --recent-days 1 --limit-locations 2`. That historical dry run does not insert weather rows but may make API requests and save raw responses. If coverage is already complete it can skip all requests.

## 4. Scheduling and Docker
The root Dockerfile uses `python:3.13.18-slim` and runs `src/scheduled_ingestion.py`. The first cycle starts immediately. The scheduler targets a 3,600-second start-to-start interval by default, subtracting elapsed execution time from the wait. Cycles are sequential; a cycle taking longer than the configured interval delays the next start. PostgreSQL is external to the container. Bind mounts preserve `data/` (including the API budget ledger) and report directories; Docker logs use bounded rotation. Save important logs to the evidence directory before they rotate. Environment variables set in one PowerShell session do not automatically carry over to another; `docker logs air-quality-new1-pipeline` can read container logs without Compose variable interpolation.

After checking provider usage budgets and ensuring that no other scheduler is running:

```powershell
docker compose config --quiet
docker compose build
docker compose up -d --no-build
docker compose ps
docker compose logs -f
# Ctrl+C stops following logs, not the running service.
# Stop only after the current cycle finishes:
docker stop air-quality-new1-pipeline
```

Step 4 CSV transformation and database quality reports run separately; Streamlit is also launched separately. Step 3 is an automated ingestion pipeline, not a fully automated end-to-end pipeline.

## 5. Validation, incremental loading and reliability
- Sensor raw snapshots are written to `.json.partial` and published as `.json` after serialization. Ingestion selects matching `.json` filenames and skips invalid JSON with an error recorded.
- Germany filtering, UTC timestamp normalization, coordinate checks (including `(0,0)`), finite numeric validation and sampling-rate checks are applied during ingestion.
- Source-specific identities and PostgreSQL uniqueness constraints prevent duplicate observations and measurements for the same keys. Overlap between V1 and V2 is preserved as distinct provenance; conflicting measurement values are recorded instead of silently overwritten.
- Each sensor record uses a database transaction. The normal sensor loader processes the latest saved snapshot per API; `--all` is a separate historical replay option, not the normal schedule.
- Both weather loaders use conditional upserts on `(location_id, source_id, observed_at)`, avoiding unchanged updates. The historical loader groups identical coordinates, normally batches 25 coordinate pairs, and skips groups with complete hourly coverage in the selected window.
- The scheduled historical window ends no later than the previous UTC day. It is also bounded by the latest sensor observation date. The standalone historical script without `--recent-days` performs a broader historical backfill; do not invoke it casually.
- HTTP retries use backoff and transient-error handling. The sensor collector allows four attempts; the reference weather loader allows four total attempts and the historical weather loader five. Both weather loaders now use `open_meteo_rate_limit.py` to reserve estimated call cost before each HTTP attempt, including retries; automatic transport retries are disabled. See Section 6.

## 6. Persistent Open-Meteo request budget

Both weather loaders share the SQLite ledger `data/runtime/open_meteo_budget.sqlite3`. The `Budget.reserve()` method uses a transaction to check and record estimated costs before each HTTP attempt. Do not delete or reset the ledger to bypass a limit. The Docker bind mount allows the host and container to share the same ledger.

| Rolling window | Internal estimated-call limit | Observed peak, 9 Dec 2026 |
|---|---:|---:|
| 60 seconds | 450 | 450 |
| 3,600 seconds | 4,500 | 4,140 |
| 86,400 seconds | 8,000 | 4,144 |
| 30 days | 250,000 | 4,144 |

For a one-model, four-variable historical request covering up to 14 days, the local cost estimate is the number of requested coordinate pairs; longer ranges use a more conservative multiplier (`ceil(days / 7)`). Reference forecast requests reserve one estimated call. HTTP batches and estimated calls are not interchangeable. The minute limit triggers pacing; longer-window exhaustion raises `BudgetDeferred`, stopping the current task/cycle rather than bypassing the budget. Already committed batches remain stored. The scheduler can attempt a new cycle at the next scheduled start. Retries reserve cost again, use backoff and honor `Retry-After` when available. The ledger retains the rolling 30-day history, not an indefinite audit archive.

The final local audit recorded 172 HTTP attempts and 4,144 estimated calls, with no recorded breaches of the four internal limits. This is not a provider-side quota audit: the ledger cannot see external applications, other independent project copies, or requests made before tracking was enabled, and its cost calculation is an estimate. Check the current provider terms and shared usage before a large run. Do not launch multiple ingestion processes for the same project unnecessarily.

## 7. Offline historical weather recovery

`step3_replay_historical_weather.py` restores missing historical weather rows from saved responses in `data/raw/open_meteo_historical/`, without calling the API. It validates source/model, variables, units, UTC timestamps, response structure and finite values. Matching uses requested coordinates rounded to six decimal places rather than trusting location IDs embedded in an older archive. The default audit mode is read-only; `--apply` registers the historical source if absent and inserts missing rows using `ON CONFLICT DO NOTHING`. Existing weather rows are preserved. Commits are per file, not one transaction for the entire archive.

```powershell
# Read-only audit; no API calls.
python -u .\Step_3_Automated_Ingestion\step3_replay_historical_weather.py
# Apply only after reviewing the audit and taking a database backup.
python -u .\Step_3_Automated_Ingestion\step3_replay_historical_weather.py --apply
```

The initial recovery on 9 December 2026 validated the 174 saved files from 8 December (the folder now holds 345 files, including later batches saved by the scheduled historical task), inserted 1,408,512 historical rows across 4,192 eligible locations, and matched all 50,518 eligible sensor location-hours. A repeated application inserted zero new rows. After a subsequent sensor load, coverage fell to 92.81% (50,518 of 54,429 location-hours); a controlled live weather update and the full incremental update restored 100% coverage for the tested snapshot. These are dated test results, not guarantees of future coverage.

## 8. Verified automated execution (9 December 2026)

Three consecutive automated Docker cycles completed successfully. The first cycle ran immediately when the container was started with `docker compose up`, and the following two were started by the scheduler at the 3,600-second interval. UTC timestamps are recorded in the logs.

| Metric | Cycle 1 | Cycle 2 | Cycle 3 | Total |
|---|---:|---:|---:|---:|
| Start time (UTC) | 09:34:31.227225 | 10:34:31.233036 | 11:34:31.234873 | — |
| Duration (seconds) | 256.52 | 114.72 | 121.98 | — |
| Waiting interval (seconds) | 3343.48 | 3485.28 | 3478.02 | — |
| Raw V1 records | 38,787 | 38,831 | 38,802 | 116,420 |
| Raw V2 records | 17,581 | 17,550 | 17,558 | 52,689 |
| Processed sensor records | 21,462 | 21,476 | 21,458 | 64,396 |
| New observations | 21,409 | 21,423 | 21,404 | 64,236 |
| New measurements | 56,014 | 55,875 | 55,937 | 167,826 |
| Reported insertion errors | 0 | 0 | 0 | 0 |
| Quality issue entries | 83 | 85 | 94 | 262 |
| Historical coordinate groups requested | 4 | 2 | 0 | 6 |
| Historical weather rows inserted/updated | 96 | 48 | 0 | 144 |
| Reference weather rows inserted/updated | 24 | 0 | 14 | 38 |
| Estimated Open-Meteo calls | 5 | 3 | 1 | 9 |

Actual start-to-start intervals were 3,600.005811 and 3,600.001837 seconds. The third cycle found complete historical coverage in the selected recent window and made no historical weather requests; the reference-point forecast still used one request. The 14 reference weather writes in the third cycle did not increase the weather table row count. The scheduler was stopped after the third successful cycle.

### Final PostgreSQL snapshot

| Table | Before automated cycles | After three cycles |
|---|---:|---:|
| `data_sources` | 4 | 4 |
| `locations` | 4,202 | 4,208 |
| `sensors` | 14,635 | 14,663 |
| `observations` | 360,502 | 424,738 |
| `measurements` | 942,006 | 1,109,832 |
| `weather_observations` | 1,509,360 | 1,509,528 |
| Total rows across six tables | 2,830,709 | 3,062,973 |

Final checks found zero duplicate-key groups across the four tested tables and zero orphan records across eight tested relationships. Eleven unit tests passed (validation and budget/retry behavior). Host-side file checks passed for seven expected raw/report/ledger/log files from the first cycle. The Dashboard displayed the new database counts after ingestion and showed newer data after refresh, without restarting Streamlit. For V1 on 8 December, 15,572 of 15,576 filtered PM records were matched with historical weather; all four excluded records were outside the configured historical weather geographic bounds. All geographically eligible PM records in that tested selection matched.

The first cycle's quality report classified 83 issues: 49 invalid measurement values, 31 invalid or placeholder coordinates, and three conflicting measurement values. Issue counts are report entries, not database insertion failures or necessarily unique physical events.

### Evidence and backup

Current local evidence is stored under `Step_3_Automated_Ingestion/evidence/`. Key evidence filenames used in the test plan include:

- `08i_Final_API_Budget_Audit.png` and `11d_Final_Post_Automation_API_Budget_Audit.png`
- `09a_Docker_Database_and_Shared_Budget_Verification.png`
- `09j_Three_Successful_Automated_Cycles.png` and `09j_Three_Automated_Cycles_Full_Log.txt`
- `10a_Dashboard_After_First_Automated_Cycle.png` and `10e_Dashboard_Refresh_Verification.png`
- `10f_Unmatched_PM_Records_Investigation.png`
- `11a_Final_Duplicate_Verification.png`, `11b_Final_Referential_Integrity_Verification.png`, `11c_Final_Database_Statistics.png`

The final database backup was created at `database_backups/air_quality_final_after_step3_20261209_145816.dump` (30,441,658 bytes). `pg_restore --list` succeeded; a full restoration test was performed on 11 December 2026 (PostgreSQL 19.0), and all six tables restored with the documented row counts. This is the final backup included in the package. Two historical weather batch files were saved after it (9 December, 18:04 and 18:05 UTC); any rows they produced are not in this backup. Raw JSON, code, reports and the budget ledger must be preserved separately. Keep backups private as appropriate, and do not commit passwords or populated environment files.

## 9. Known limitations and verification scope

- Hourly snapshot polling can miss intervening sensor readings; a 15-minute dashboard aggregation is not a 15-minute collection schedule.
- Historical weather is model-derived, not directly measured by air-quality sensors. The scheduled window covers the latest completed UTC day; current-day historical matching may be unavailable, and older gaps are not automatically repaired by the one-day window. After the first scheduled cycle, completed days had 54,429/54,429 matching eligible location-hours, while the current-day-or-later group had 0/3,917. Do not report 100% coverage across all dates indiscriminately.
- The historical weather scope is Germany (`DE`), latitude 47–56 and longitude 5–16. A broader air-quality selection can include records outside these bounds.
- Source-specific uniqueness does not remove overlap between V1 and V2. Source records are retained separately pending an approved source-priority policy. Dashboard totals are not unique physical events.
- Task dependencies are sequential and failed subprocesses stop the current cycle; no independent live failure-injection test was performed. Budget/retry unit tests used controlled conditions. Three successful cycles do not establish indefinite reliability.
- Step 4 transformation and Step 5 serving are separate from the scheduled ingestion pipeline. Their full acceptance tests, statistical validation, and documentation are outside the scope of this Step 3 verification. These Step 3 tests do not by themselves demonstrate full project automation or formal job/dataset/column lineage; Pandera schema validation is part of Step 4 and is documented in `README_Step_4.md`.

## 10. Reproduce verification

```powershell
python .\Step_3_Automated_Ingestion\test_db_connection.py
python -m unittest discover -s .\Step_3_Automated_Ingestion\tests -v
```

After connection and unit checks, record a database baseline; audit duplicates and relationships; check the local budget; test replay/idempotency with existing raw data before issuing live requests; run controlled automated cycles only within the available budget. Record start timestamps, raw/report files, new row counts and relevant dashboard screenshots. Stop the scheduler after the desired test cycles complete and create a timestamped database backup. Treat every run's counts as a new snapshot rather than assuming the dated figures above will recur.

## 11. Upstream documentation

- Sensor.Community API: https://github.com/opendata-stuttgart/meta/wiki/EN-APIs
- Open-Meteo Historical Forecast: https://open-meteo.com/en/docs/historical-forecast-api
- Open-Meteo Forecast: https://open-meteo.com/en/docs
- Open-Meteo usage terms and pricing: https://open-meteo.com/en/terms and https://open-meteo.com/en/pricing
- Open-Meteo attribution: https://open-meteo.com/en/license
