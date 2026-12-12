# Step 2 — Database and Storage Architecture

## Deliverables
- `database/schema.sql` — PostgreSQL DDL for six related tables.
- `database/database_erd.md` — Mermaid ERD source.
- `database/verify_foreign_keys.sql` — query for inspecting foreign-key relationships.
- `evidence/database/` — ERD and database evidence screenshots.

## Database design
DBMS: PostgreSQL 18.

The six tables are:
1. `data_sources`
2. `locations`
3. `sensors`
4. `observations`
5. `measurements`
6. `weather_observations`

The supplied `schema.sql` declares eight foreign-key relationships. The original development database was named `air_quality_db`. The final handover backup is intended to be restored into a new database named `air_quality_final`, which matches the application and Docker Compose defaults.

## Final backup
The current custom-format database backup is stored at:
`database_backups/air_quality_final_after_step3_20261209_145816.dump`

The backup was created from the `air_quality_final` database on 9 December 2026, after three automated Step 3 cycles, using PostgreSQL 18.7. Its archive listing was validated with `pg_restore --list`. See `TEAM_HANDOVER_README.txt` for the restore procedure.

## Final database snapshot
The final backup contains:
- 4 data sources (Sensor.Community V1, Sensor.Community V2, Open-Meteo Weather, Open-Meteo Historical Weather).
- 4,208 locations.
- 14,663 sensors.
- 424,738 observations.
- 1,109,832 measurements.
- 1,509,528 weather observations (1,509,456 location-specific historical rows and 72 reference-point forecast rows).

The final Step 3 checks found zero duplicate-key groups and zero orphan records across the eight foreign-key relationships. The six-table schema was not changed by Step 3; historical weather uses the existing `weather_observations` table with its own source record.

## Scope and notes
- Sensor.Community records are filtered to Germany (`country_code = DE`) during ingestion/transformation.
- Timestamps are stored as UTC-naive PostgreSQL timestamps under the project's UTC convention.
- `schema.sql` is the canonical schema definition. Use `verify_foreign_keys.sql` against a restored database when validating its live constraints.
- Never store PostgreSQL passwords in SQL, source files, screenshots, or the shared ZIP.

## Evidence descriptions

- `evidence/database/database_erd.png` — Entity-Relationship Diagram (ERD) showing the six PostgreSQL tables and their relationships.
- `evidence/database/database_foreign_keys.png` — pgAdmin query results confirming eight foreign-key relationships in the `air_quality_final` database.
