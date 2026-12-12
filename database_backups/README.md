# Database backup

`air_quality_final_after_step3_20261209_145816.dump` is a PostgreSQL 18.7 custom-format dump of the `air_quality_final` database, created on 9 December 2026 after three automated Docker ingestion cycles. It is the only (and latest) backup in this package.

| Table | Rows |
|---|---:|
| `data_sources` | 4 |
| `locations` | 4,208 |
| `sensors` | 14,663 |
| `observations` | 424,738 |
| `measurements` | 1,109,832 |
| `weather_observations` | 1,509,528 |

Restore it into a newly created empty database named `air_quality_final` to match the defaults in `db_config.py`, `Step_5_Data_Serving/db_connection.py`, and `compose.yaml`. The dashboard's Weather & Air Quality Comparison needs the historical weather rows in this backup.

See `TEAM_HANDOVER_README.txt` for the Windows PowerShell restore command. The archive listing was validated with `pg_restore --list`; a full restore into a separate test database was performed on 11 December 2026 (PostgreSQL 19.0), and all six tables restored with the documented row counts.
