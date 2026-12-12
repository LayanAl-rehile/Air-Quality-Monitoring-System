# Step 4 — Data Transformation, Validation, and Historical Update

## 1. Purpose

Step 4 transforms preserved Sensor.Community V1/V2 JSON snapshots into a traceable CSV dataset, classifies quality issues, creates a PM review queue, and validates the PostgreSQL database.

Step 4 is a separate manual stage. It is not called by the hourly Step 3 scheduler.

## 2. Inputs and outputs

**Inputs:**
- `data/raw/sensor_community_v1_*.json`
- `data/raw/sensor_community_v2_*.json`

**Outputs:**
- `data/processed/cleaned_sensor_measurements.csv` — all transformed measurement rows, including rows marked for review.
- `data/processed/quarantined_pm_measurements.csv` — P1/P2 readings outside the configured review range.
- `Step_4_Data_Transformation/reports/data_quality_report.json` — generated database quality report.
- `Step_4_Data_Transformation/reports/historical_update_report.json` — generated only when the optional historical database updater is run. No stale historical-update report is included in this release.

## 3. Transformation rules

The transformation:

1. Reads valid V1/V2 JSON snapshots in deterministic filename order.
2. Keeps Germany records (`country == DE`).
3. Flattens nested sensor, location, and measurement data.
4. Rejects non-finite values from numeric conversion and flags missing/non-finite measurements.
5. Normalizes timezone-aware timestamps to UTC and stores them as naive UTC timestamps.
6. Validates identifiers, timestamps, coordinate bounds, placeholder `(0,0)` coordinates, sampling rates, and measurement-type length.
7. Adds `source_version` and `source_filename` provenance fields.
8. Flags P1/P2 values below 0 or above 1000 for review and writes those PM rows to the separate review queue.

`valid` means the row passed the implemented transformation checks. `needs_review` means one or more checks require attention; the row is retained in the complete transformed CSV. The PM threshold is a review heuristic, not proof that a sensor is faulty.

## 4. Final transformation results

The latest transformation was completed successfully using 55 unique V1/V2 raw snapshot files (28 V1 and 27 V2).

The transformation applied the Germany scope (`country == DE`).

| Metric | Result |
|---|---:|
| Unique raw source files | 55 |
| V1 raw snapshot files | 28 |
| V2 raw snapshot files | 27 |
| Raw German records processed | 597,701 |
| Records skipped outside Germany | 970,179 |
| Malformed or unexpected files skipped | 0 |
| Transformed measurement rows | 1,562,156 |
| Rows marked valid | 1,554,038 |
| Rows marked needs_review | 8,118 |
| PM review-queue rows | 3,720 |

The transformed CSV contains:
- V1 measurement rows: 1,085,558.
- V2 measurement rows: 476,598.

The 8,118 rows marked for review are classified as:

| Issue | Rows |
|---|---:|
| PM value outside review range | 3,720 |
| Missing or non-finite measurement value | 2,243 |
| Placeholder coordinates | 2,009 |
| Conflicting measurement value | 146 |
| **Total** | **8,118** |

Pandera schema validation passed successfully during the transformation.

### Additional CSV verification

A separate read-only verification of the generated CSV files confirmed:

| Verification | Result |
|---|---:|
| Valid rows | 1,554,038 |
| Rows needing review | 8,118 |
| V1 measurement rows | 1,085,558 |
| V2 measurement rows | 476,598 |
| Germany records | 1,562,156 |
| PM review queue rows | 3,720 |

The PM review queue contains:
- P1: 3,680 rows.
- P2: 40 rows.

All 1,562,156 transformed rows belong to Germany (`DE`). The quality-status counts and PM review queue totals match the transformation summary.

The generated files are:
- `data/processed/cleaned_sensor_measurements.csv`
- `data/processed/quarantined_pm_measurements.csv`

The PM threshold is a review heuristic, not proof that a sensor is faulty. Rows marked for review remain available in the complete transformed dataset.

The transformation completed successfully without running the historical database updater.

## 5. CSV and PostgreSQL Identity Comparison

A read-only comparison was run on 11 December 2026 between the cleaned CSV dataset and the final `air_quality_final` database (the database in `database_backups/air_quality_final_after_step3_20261209_145816.dump`).

### 5.1 Comparison Method

The comparison was limited to Sensor.Community records from Germany (`country_code = 'DE'`).

The identity key used was:

`(source_version, record_id, measurement_type)`

The corresponding PostgreSQL fields were:
- `data_sources.api_version`
- `observations.external_record_id`
- `measurements.measurement_type`

### 5.2 Overall Results

| Metric | Count |
|---|---:|
| CSV total rows | 1,562,156 |
| CSV unique identities | 1,562,083 |
| Database unique identities | 1,109,832 |
| Matched identities | 1,109,832 |
| CSV-only identities | 452,251 |
| Database-only identities | 0 |

### 5.3 Results by API Version

| Metric | V1 | V2 |
|---|---:|---:|
| CSV identities | 1,085,558 | 476,525 |
| Database identities | 775,201 | 334,631 |
| Matched identities | 775,201 | 334,631 |
| CSV-only identities | 310,357 | 141,894 |
| Database-only identities | 0 | 0 |

### 5.4 Interpretation

Every measurement identity stored in the final database (1,109,832 of 1,109,832) exists in the cleaned CSV, and the database contains no identity that is absent from the CSV.

The CSV-only identities are expected. The CSV is built from all 55 raw sensor snapshots, while the final database was loaded from a subset of them. A per-file check against the final backup showed:
- 39 snapshots are loaded (24 November – 7 December 01:00 UTC, and 8 December 16:20 UTC – 9 December 11:34 UTC); each matches the database for about 99.6–99.9% of its CSV rows.
- 16 snapshots (8 V1 and 8 V2, collected between 7 December 15:45 UTC and 8 December 15:24 UTC) are in the CSV but not in this database. They account for 449,268 CSV rows.
- The remaining roughly 3,000 CSV-only rows come from loaded snapshots and are rows that Step 3 ingestion validation did not store (for example missing/non-finite values or placeholder coordinates, which the CSV keeps and marks as `needs_review`).

The comparison used read-only database access. No database records were modified.

## 6. Database quality report

The database quality report was regenerated on 11 December 2026 against the final `air_quality_final` database. The validation scope is Germany (`country_code = 'DE'`).

| Metric | Result | Status |
|---|---:|---|
| Total observations | 424,738 | INFO |
| Total measurements | 1,109,832 | INFO |
| Total sensors | 14,663 | INFO |
| Total locations | 4,208 | INFO |
| Measurements with missing or non-finite values | 0 | PASS |
| PM measurements outside review range (<0 or >1000) | 2,719 | REVIEW |
| German observations missing their own location | 0 | PASS |
| Locations with invalid latitude | 0 | PASS |
| Locations with invalid longitude | 0 | PASS |
| Placeholder (0,0) locations | 0 | PASS |
| Observations with negative sampling rate | 0 | PASS |
| German observations with missing sampling rate | 424,738 | INFO |
| Duplicate observations | 0 | PASS |
| Duplicate measurements | 0 | PASS |
| Sensors without sensor type | 0 | PASS |
| Observations whose sensor source differs | 0 | PASS |
| Observations with no resolvable location (country unknown) | 0 | PASS |
| Locations with unknown country | 0 | PASS |

The report distinguishes informational counts (`INFO`), checks with no detected issues (`PASS`), and records requiring investigation (`REVIEW`).

All German observations have a missing sampling rate. This is informational because the field is nullable in the schema and the Sensor.Community records used do not supply it; it is not a validation failure.

The only `REVIEW` item is 2,719 PM measurements outside the 0–1000 review range. They are retained for investigation; the threshold is a review heuristic, not proof that a sensor is faulty.

The report is saved as `Step_4_Data_Transformation/reports/data_quality_report.json`.

## 7. Historical database update

`scripts/update_historical_data.py` is an optional database-writing backfill utility. It preserves existing sensor/observation/measurement values on conflicts, supports adding missing measurement types to existing observations, validates records before related inserts, and writes a detailed issue report.

Do not run this utility merely to refresh the dashboard. Step 3 already ingests new live observations. Run the historical updater only when a historical backfill is explicitly required, and take a fresh database backup first.

The historical updater was not run as part of the latest transformation verification.

## 8. Unit tests and verification

Run from the project root:

```powershell
python -m unittest discover -s .\Step_4_Data_Transformation\tests -v
```

The complete Step 4 test suite passed **71 tests** successfully in the latest test run.

The transformation verification also confirmed:
- Pandera schema validation passed.
- The generated CSV files were readable.
- The cleaned CSV contains 1,562,156 rows.
- The PM review queue contains 3,720 rows.
- The quality-status totals match the transformation summary.

The CSV verification was read-only and did not modify PostgreSQL.

## 9. Current limitations

- Snapshot rows overlap in time; transformed CSV row count is not the same as unique database measurement count.
- Cross-source overlap is not automatically deduplicated.
- PM outliers and conflicting measurement variants remain visible for review.
- The raw snapshots are a finite collection, not a complete history of every sensor measurement.
- The final database was loaded from 39 of the 55 raw sensor snapshots, so the CSV contains more identities than the database (see Section 5.4).
- `compare_csv_database.py` imports `psycopg2`; the `psycopg2-binary` package it needs is pinned in the root `requirements.txt`.
- The historical database updater is optional and should only be used when a historical backfill is explicitly required.
