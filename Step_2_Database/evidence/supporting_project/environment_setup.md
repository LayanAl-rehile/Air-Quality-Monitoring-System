# Development Environment Setup

## Project
Air Quality Monitoring, Analysis, and IoT Sensor Data Validation System.

## Environment used
- Operating system: Windows 11
- Editor: Visual Studio Code
- Python: 3.13
- Database: PostgreSQL 18
- Container runtime: Docker Desktop
- Dashboard: Streamlit

## Main project folders
- `src/` — raw collection and scheduler entry points.
- `Step_2_Database/` — schema, ERD, and foreign-key verification SQL.
- `Step_3_Automated_Ingestion/` — integrated API/database ingestion.
- `Step_4_Data_Transformation/` — transformation, validation, and optional historical updater.
- `Step_5_Data_Serving/` — Streamlit dashboard.
- `data/raw/` — preserved API JSON snapshots.
- `data/processed/` — transformed CSV outputs.
- `docs/` — source documentation and evidence.

Database credentials are configured through environment variables and are not stored in this document.
