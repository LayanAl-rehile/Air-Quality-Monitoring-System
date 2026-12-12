## Step 2 — Database and Storage Architecture

### 1. Database Overview

PostgreSQL 18 was selected as the relational database management system for storing and organizing the air-quality monitoring data. The database schema consists of six related tables designed to maintain data integrity and represent the relationships between data sources, geographic locations, sensors, observations, measurements, and weather records.

### 2. Database Schema

The database contains the following tables:

1. **data_sources:** Stores information about the data providers and API versions.
2. **locations:** Stores geographic information, including latitude, longitude, altitude, and country code.
3. **sensors:** Stores sensor identifiers and metadata, linked to their data sources and locations.
4. **observations:** Stores sensor observation records, including the sensor, source, timestamp, and location.
5. **measurements:** Stores individual measurement types and values associated with each observation.
6. **weather_observations:** Stores weather variables, including temperature, relative humidity, wind speed, and surface pressure.

### 3. Relationships and Referential Integrity

The schema defines eight foreign-key relationships to maintain referential integrity between the six tables.

The relationships connect sensors to locations and data sources, observations to sensors, data sources and locations, measurements to observations, and weather observations to locations and data sources.

The Entity-Relationship Diagram (ERD) documents the database structure and these relationships.

The foreign-key verification query was executed in pgAdmin against the restored `air_quality_final` database. The query returned eight foreign-key relationships, confirming the expected relationships in the live database.

### 4. Database Validation Results

The final database snapshot (after the Step 3 automated cycles, 9 December 2026) contains:

| Table | Number of records |
|---|---:|
| data_sources | 4 |
| locations | 4,208 |
| sensors | 14,663 |
| observations | 424,738 |
| measurements | 1,109,832 |
| weather_observations | 1,509,528 |

The `weather_observations` table holds 1,509,456 location-specific historical weather rows (Open-Meteo Historical Forecast, ICON-D2) and 72 reference-point forecast rows.

The final Step 3 checks recorded zero duplicate-key groups and zero orphan records across the eight foreign-key relationships. Particulate-matter readings outside the configured review range are flagged and retained for investigation rather than deleted.

### 5. Backup and Storage

A PostgreSQL custom-format backup is provided as:

`database_backups/air_quality_final_after_step3_20261209_145816.dump`

The archive was validated using `pg_restore --list`. The six tables, their records and the eight foreign-key relationships were verified through pgAdmin in the `air_quality_final` database. A full restore into a separate test database was later performed on 11 December 2026 (PostgreSQL 19.0), and all six tables restored with the documented row counts.

### 6. Evidence and Deliverables

The Step 2 folder includes:

- `database/schema.sql` — PostgreSQL table definitions and constraints.
- `database/database_erd.md` — Mermaid source for the ERD.
- `database/verify_foreign_keys.sql` — SQL query for checking foreign-key relationships.
- `evidence/database/database_erd.png` — Database ERD screenshot.
- `evidence/database/database_foreign_keys.png` — pgAdmin evidence showing the eight foreign-key relationships.
- `Step_2_README.md` — Step 2 documentation and database notes.

These deliverables document the database design, relationships, validation evidence, and storage structure.