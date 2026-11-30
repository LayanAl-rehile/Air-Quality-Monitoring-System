AIR QUALITY MONITORING PROJECT - TEAM HANDOVER

This package contains the current project files, source code,
raw data, database backup, Docker configuration and reports.

DATABASE RESTORE
1. Install PostgreSQL 18.
2. Create the database if it does not exist:
   createdb -U postgres air_quality_final
3. Restore the supplied backup:
   pg_restore -U postgres -d air_quality_final --no-owner --no-privileges "Step_3_Automated_Ingestion/database_backup/air_quality_final_latest.dump"

DOCKER RUN
1. Install and start Docker Desktop.
2. Set the database password in PowerShell:
   $env:AIR_QUALITY_DB_PASSWORD = "YOUR_DATABASE_PASSWORD"
3. From the project folder run:
   docker compose up --build -d

The database password is intentionally not included.
The Docker container connects to PostgreSQL on the host machine.

IMPORTANT
Open the project documentation and final review report
for project details, implementation notes and test evidence.
