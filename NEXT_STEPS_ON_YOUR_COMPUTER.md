# Recipient Setup Checklist

This checklist is for a teammate or instructor who wants to reproduce the supplied project.

1. Install PostgreSQL 18, Python 3.13, and (if running the scheduler) Docker Desktop.
2. Create an empty database named `air_quality_final`.
3. Restore `database_backups/air_quality_final_after_step3_20261209_145816.dump` into that database. The restore command is in `TEAM_HANDOVER_README.txt`.
4. Configure `AIR_QUALITY_DB_HOST`, `AIR_QUALITY_DB_PORT`, `AIR_QUALITY_DB_NAME`, `AIR_QUALITY_DB_USER`, and `AIR_QUALITY_DB_PASSWORD` in the PowerShell session.
5. Install root and Step 5 requirements.
6. Start the dashboard with `python -m streamlit run .\\Step_5_Data_Serving\\app.py`.
7. If a live collection is required, run one cycle of `Step_3_Automated_Ingestion/step3_automated_pipeline.py`.
8. Start the recurring hourly Docker scheduler only when continuous collection is intended. It performs a live ingestion cycle immediately on startup.
9. Run Step 4 transformation and validation separately when updated processed outputs are needed.

Do not run the historical database updater unless a historical backfill is required. It writes to PostgreSQL. Do not put a real password in project files or shared screenshots.

The archive listing for the supplied database dump was validated. A full restore into a separate database was performed on 11 December 2026 (PostgreSQL 19.0), and all six tables restored with the documented row counts.
