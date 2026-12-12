# Report verification evidence

Queries, scripts and outputs used on 11 December 2026 to verify the results reported in Sections 4.4, 6.1, 9 and 11 of the final report. The SQL queries were run against a database restored from `database_backups/air_quality_final_after_step3_20261209_145816.dump`; the Python checks were run on the 55 raw sensor snapshots in `data/raw/`.

| File | Supports |
|---|---|
| `verify_matched_locations.sql`, `verify_matched_locations_output.txt` | Section 4.4.6: matched locations and location-hours |
| `4.4_pm10_pm25_pairing.sql`, `4.4_pm10_pm25_pairing_output.txt` | Sections 4.4.7 and 6.1.1: PM10/PM2.5 pairing and saturated P2 values |
| `6.1_db_anomaly_queries.sql`, `6.1_db_anomaly_queries_output.txt` | Section 6.1: database anomaly counts |
| `6.1_raw_file_checks.py`, `6.1_raw_file_checks_output.txt` | Section 6.1: raw-file checks (non-finite values, placeholder coordinates, sampling rate) |
| `6.1_v2_duplicate_ids.py`, `6.1_v2_duplicate_ids_output.txt` | Section 6.1.4: repeated V2 record IDs |
| `9_unit_test_run_output.txt` | Section 9.1: unit test re-run (86 tests) |
| `9_backup_full_restore_test.txt` | Section 9.2, ST-16: full restore of the final backup |
| `11_results_queries.sql`, `11_results_queries_output.txt` | Section 11.3: PM statistics and PM–weather correlations |
