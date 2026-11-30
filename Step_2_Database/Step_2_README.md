# Step 2 — Database and Storage Architecture

## Main Step 2 deliverables
- `database/schema.sql` — PostgreSQL DDL for the six related tables: `data_sources`, `locations`, `sensors`, `observations`, `measurements`, and `weather_observations`.
- `database/database_erd.md` — editable Mermaid ERD source showing the six tables and their relationships.
- `database/verify_foreign_keys.sql` — query used to list and verify foreign-key relationships in the PostgreSQL `public` schema.
- `evidence/database/` — ERD image and screenshot of the foreign-key query results.

## Supporting project evidence
`evidence/supporting_project/` contains the other unique screenshots and the environment setup note supplied with the evidence archive. Some of these screenshots document earlier source/API/Docker/data checks and are included for completeness; they are supporting project evidence, not additional Step 2 database deliverables. Duplicate ERD image copies were removed.

## Database details
- DBMS: PostgreSQL
- Original development database name: `air_quality_db`
- Restored working database used for the current team handover: `air_quality_final` (the database name is configurable; the schema remains the six-table design below).
- Designed tables: 6
- Foreign-key relationships represented in the ERD: 8

## Important verification note
The SQL file is the current intended schema definition. It contains six tables and eight foreign keys, including the relationship between `observations.location_id` and `locations.location_id`.
During earlier pgAdmin work, `source_id` was added to the existing `weather_observations` table using an `ALTER TABLE` statement.
An earlier database verification reported six tables, seven foreign keys, and 38 constraints. However, this result represents an earlier database state and does not confirm the current eight-foreign-key design.
The current database has not been reverified against `schema.sql`. Therefore, `schema.sql` should be treated as the canonical schema definition, and `database/verify_foreign_keys.sql` can be used to verify the database when PostgreSQL is available.

The empty `inspect_database_structure.py` file was intentionally not included because it contained no code. No database dump is stored inside the Step 2 folder. The Step 3 handover separately includes `Step_3_Automated_Ingestion/database_backup/air_quality_final_latest.dump`. Do not store database passwords in the project files.
