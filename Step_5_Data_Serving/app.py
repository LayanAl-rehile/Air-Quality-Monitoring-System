
import json
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from db_connection import get_connection


# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Air Quality Monitoring Dashboard",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw"

REPORT_DIR = (
    PROJECT_ROOT
    / "Step_3_Automated_Ingestion"
    / "reports"
)

GREEN = "#398B70"
DARK_GREEN = "#183D36"
GOLD = "#D6A75D"
TEXT = "#263C35"
MUTED = "#687C72"

# =====================================================
# 2. PROFESSIONAL LIGHT THEME
# =====================================================

st.markdown(
    """
    <style>
    /* Fixed Air Quality identity: calm Sage Green. The dashboard intentionally
       keeps one consistent palette regardless of Streamlit's Light/Dark menu. */
    :root {
        --aq-bg: #EAF1E9;
        --aq-surface: #F8FAF7;
        --aq-panel: #DCE9DC;
        --aq-panel-border: #B8CDB9;
        --aq-text: #263B31;
        --aq-muted: #53695B;
        --aq-accent: #3E8064;
        --aq-accent-dark: #285640;
    }

    html, body, .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] {
        background: #EAF1E9 !important;
        color: #263B31 !important;
    }
    [data-testid="stHeader"] { background: #EAF1E9 !important; }
    [data-testid="stSidebar"] {
        background: #E1EBE1 !important;
        border-right: 1px solid #B8CDB9 !important;
    }
    [data-testid="stSidebar"] * { color: #263B31 !important; }
    .block-container { max-width: 1450px; padding-top: 2rem; padding-bottom: 3rem; }

    h1, h2, h3, h4, p, label, li,
    [data-testid="stMarkdownContainer"],
    [data-testid="stCaptionContainer"] {
        color: #263B31 !important;
    }
    .section-description, .dashboard-footer { color: #53695B !important; }
    .dashboard-footer { text-align: center; padding: 25px; font-size: .85rem; }

    [data-testid="stMetric"] {
        background: #F8FAF7 !important;
        border: 1px solid #B8CDB9 !important;
        border-radius: 13px;
        padding: 17px;
        box-shadow: none !important;
    }
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"],
    [data-testid="stMetricDelta"] { color: #263B31 !important; }
    [data-testid="stMetricLabel"] { opacity: .9; }
    [data-testid="stMetricValue"] { font-weight: 700; }

    [data-testid="stDataFrame"], [data-testid="stTable"] {
        background: #F8FAF7 !important;
        border: 1px solid #B8CDB9 !important;
        border-radius: 12px !important;
        overflow: hidden;
        color: #263B31 !important;
    }
    [data-testid="stTable"] table,
    [data-testid="stTable"] th,
    [data-testid="stTable"] td {
        background: #F8FAF7 !important;
        color: #263B31 !important;
        border-color: #D3E0D3 !important;
    }
    div[data-testid="stPlotlyChart"] {
        background: #F8FAF7 !important;
        border: 1px solid #B8CDB9 !important;
        border-radius: 13px;
        padding: 9px;
        box-shadow: none !important;
    }

    /* Database status and report panels use a calm sage surface. */
    .database-status, .report-panel {
        display: block;
        /* One calm, flat sage surface: no darker backing layer, blur, or shadow. */
        background: #E4EEE5 !important;
        color: #285640 !important;
        border: 1px solid #C6D8C8 !important;
        border-radius: 9px !important;
        padding: 11px 15px;
        font-weight: 600;
        font-size: .84rem;
        line-height: 1.5;
        box-shadow: none !important;
        backdrop-filter: none !important;
        opacity: 1 !important;
    }
    .database-status { text-align: center; white-space: nowrap; margin-top: 8px; }
    .report-panel { margin: 14px 0; }
    .report-panel * {
        color: #285640 !important;
        font-size: .84rem !important;
        opacity: 1 !important;
        text-shadow: none !important;
        filter: none !important;
    }
    .report-panel strong { font-size: .86rem !important; }

    /* Sage Green styling for Streamlit alert surfaces (warning background included). */
    [data-testid="stAlert"],
    [data-testid="stAlert"] > div,
    [data-testid="stAlert"] [role="alert"],
    [data-testid="stAlert"] [data-testid="stAlertContent"] {
        background: #E4EEE5 !important;
        border: 1px solid #B8CDB9 !important;
        border-radius: 10px !important;
        color: #285640 !important;
        box-shadow: none !important;
    }
    [data-testid="stAlert"] *,
    [data-testid="stAlert"] p {
        color: #285640 !important;
        -webkit-text-fill-color: #285640 !important;
    }
    [data-testid="stAlert"] svg {
        color: #3E8064 !important;
        fill: #3E8064 !important;
    }

    /* Sidebar source/scope notes use deep green for contrast on the sage sidebar. */
    .sidebar-fixed-note {
        color: #285640 !important;
        opacity: 1 !important;
        font-size: .82rem;
        margin-top: 8px;
    }

    /* The multiselect's small search/input area should blend into its field. */
    [data-testid="stMultiSelect"] input {
        background: transparent !important;
        color: #263B31 !important;
        -webkit-text-fill-color: #263B31 !important;
        box-shadow: none !important;
    }

    div.stButton > button,
    [data-testid="stSidebar"] div.stButton > button {
        background: #285640 !important;
        color: #FFFFFF !important;
        border: 1px solid #285640 !important;
        border-radius: 8px !important;
        font-weight: 600;
        box-shadow: none !important;
    }
    div.stButton > button:hover {
        background: #3E8064 !important;
        border-color: #3E8064 !important;
        color: #FFFFFF !important;
    }
    div.stButton > button *,
    [data-testid="stSidebar"] div.stButton > button *,
    div.stButton > button p {
        color: #F8FAF7 !important;
        -webkit-text-fill-color: #F8FAF7 !important;
    }
    hr { border-color: #B8CDB9 !important; }

    /* Inputs and calendar controls use the same readable fixed palette. */
    input, textarea,
    [data-baseweb="input"], [data-baseweb="select"] > div {
        background: #F8FAF7 !important;
        color: #263B31 !important;
        -webkit-text-fill-color: #263B31 !important;
        border-color: #B8CDB9 !important;
    }
    [data-testid="stDateTimeInput"] button,
    [data-testid="stDateInput"] button,
    [data-testid="stTimeInput"] button,
    [data-testid="stDateTimeInput"] svg,
    [data-testid="stDateInput"] svg,
    [data-testid="stTimeInput"] svg {
        color: #263B31 !important;
        fill: #263B31 !important;
    }
    [data-testid="stExpander"] {
        background: #F8FAF7 !important;
        border: 1px solid #B8CDB9 !important;
        border-radius: 10px !important;
    }
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary * {
        color: #263B31 !important;
        background: transparent !important;
        font-weight: 600 !important;
    }
    [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] {
        background: #DCE9DC !important;
        border: 1px solid #B8CDB9 !important;
    }
    [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] * {
        color: #263B31 !important;
    }
    

    /* Date/time fields only: keep the actual date-entry box on the same calm
       sage surface in both app themes. Labels and the surrounding sidebar are
       not painted by this rule. */
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] [data-baseweb="input"],
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] [data-baseweb="input"] > div,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] [data-baseweb="input"] > div > div,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] input,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] input[type="text"] {
        background: #E5EEE7 !important;
        background-color: #E5EEE7 !important;
        color: #244438 !important;
        -webkit-text-fill-color: #244438 !important;
        caret-color: #244438 !important;
        color-scheme: light !important;
        border-color: #A8BDAF !important;
        box-shadow: none !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] [data-baseweb="input"] {
        border: 1px solid #A8BDAF !important;
        border-radius: 9px !important;
        overflow: hidden !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] button,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] button:hover,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] button:focus {
        background: #E5EEE7 !important;
        background-color: #E5EEE7 !important;
        color: #285640 !important;
        border: 0 !important;
        box-shadow: none !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] button svg {
        background: transparent !important;
        fill: none !important;
        stroke: #285640 !important;
        color: #285640 !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] label,
    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] label * {
        background: transparent !important;
        color: #263B31 !important;
        -webkit-text-fill-color: #263B31 !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] input::placeholder {
        color: #587366 !important;
        -webkit-text-fill-color: #587366 !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebar"] [data-testid="stDateTimeInput"] [data-baseweb="input"]:focus-within {
        border-color: #527D68 !important;
        box-shadow: 0 0 0 1px #527D68 !important;
    }

    /* Keep the measurement selector styling separate from date/time fields. */
    [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div {
        background: #E5EEE7 !important;
        border: 1px solid #A8BDAF !important;
        box-shadow: none !important;
    }

    [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] {
        background: #C8DCCB !important;
        border: 1px solid #A8BDAF !important;
        box-shadow: none !important;
    }

    [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] *,
    [data-testid="stSidebar"] [data-testid="stMultiSelect"] input,
    [data-testid="stSidebar"] [data-testid="stMultiSelect"] input::placeholder {
        color: #244438 !important;
        -webkit-text-fill-color: #244438 !important;
    }

    [data-testid="stSidebar"] [data-testid="stMultiSelect"] svg {
        color: #285640 !important;
        fill: #285640 !important;
    }

</style>
    """,
    unsafe_allow_html=True
)


# =====================================================
# 3. DATABASE FUNCTIONS
# =====================================================

def read_query_dataframe(query, connection, params=None):
    """Execute a parameterized PostgreSQL query and return a DataFrame."""

    with connection.cursor() as cursor:

        cursor.execute(query, params)

        columns = [
            column.name
            for column in cursor.description
        ]

        rows = cursor.fetchall()

    return pd.DataFrame.from_records(
        rows,
        columns=columns,
        coerce_float=True
    )


@st.cache_data(ttl=60)
def get_database_overview():

    query = """
        SELECT
            (SELECT COUNT(*) FROM observations)
                AS total_observations,

            (SELECT COUNT(*) FROM measurements)
                AS total_measurements,

            (SELECT COUNT(*) FROM sensors)
                AS total_sensors,

            (SELECT COUNT(*) FROM locations)
                AS total_locations,

            (SELECT MAX(observed_at) FROM observations)
                AS latest_observation,

            (
                SELECT COUNT(*)
                FROM measurements
                WHERE measurement_value IS NULL
                   OR measurement_value::text
                      IN ('NaN', 'Infinity', '-Infinity')
            ) AS missing_or_nonfinite_measurements,

            (
                SELECT COUNT(*)
                FROM measurements
                WHERE measurement_type IN ('P1', 'P2')
                  AND measurement_value < 0
            ) AS negative_pm_measurements,

            (
                SELECT COUNT(*)
                FROM (
                    SELECT o.external_record_id, s.external_sensor_id, o.observed_at
                    FROM observations o
                    JOIN sensors s ON s.sensor_id = o.sensor_id
                    GROUP BY o.external_record_id, s.external_sensor_id, o.observed_at
                    HAVING COUNT(DISTINCT o.source_id) > 1
                ) overlap_groups
            ) AS cross_source_overlap_groups;
    """

    with get_connection() as connection:
        return read_query_dataframe(query, connection).iloc[0]


@st.cache_data(ttl=60)
def get_date_bounds():

    query = """
        SELECT
            MIN(o.observed_at) AS min_datetime,
            MAX(o.observed_at) AS max_datetime
        FROM measurements m
        JOIN observations o
            ON m.observation_id = o.observation_id
        JOIN locations l
            ON o.location_id = l.location_id
        WHERE m.measurement_type IN ('P1', 'P2')
          AND l.country_code = 'DE'
          AND m.measurement_value BETWEEN 0 AND 1000;
    """

    with get_connection() as connection:
        return read_query_dataframe(query, connection).iloc[0]


@st.cache_data(ttl=60)
def get_measurement_summary(start_datetime, end_datetime, types, sources):

    query = """
        SELECT
            m.measurement_type,
            COUNT(*) AS total_records,
            ROUND(AVG(m.measurement_value), 2) AS average_value,
            ROUND(MIN(m.measurement_value), 2) AS minimum_value,
            ROUND(MAX(m.measurement_value), 2) AS maximum_value
        FROM measurements m
        JOIN observations o
            ON m.observation_id = o.observation_id
        JOIN locations l
            ON o.location_id = l.location_id
        JOIN data_sources ds ON o.source_id = ds.source_id
        WHERE l.country_code = 'DE'
          AND m.measurement_type = ANY(%s)
          AND ds.source_name = ANY(%s)
          AND o.observed_at >= %s
          AND o.observed_at < %s
          AND m.measurement_value IS NOT NULL
          AND m.measurement_value::text
              NOT IN ('NaN', 'Infinity', '-Infinity')
          AND m.measurement_value BETWEEN 0 AND 1000
        GROUP BY m.measurement_type
        ORDER BY m.measurement_type;
    """

    with get_connection() as connection:
        return read_query_dataframe(
            query,
            connection,
            params=(list(types), list(sources), start_datetime, end_datetime)
        )


@st.cache_data(ttl=60)
def get_time_series(start_datetime, end_datetime, types, sources):
    """Return pollutant averages in 15-minute or hourly time buckets.

    Short windows use 15-minute buckets for a more useful trend view.
    Longer windows use hourly buckets to keep the chart readable.
    """
    duration = end_datetime - start_datetime

    if duration <= timedelta(hours=24):
        time_bucket_sql = """(
            DATE_TRUNC('hour', o.observed_at)
            + FLOOR(EXTRACT(MINUTE FROM o.observed_at) / 15)
              * INTERVAL '15 minutes'
        )"""
    else:
        time_bucket_sql = "DATE_TRUNC('hour', o.observed_at)"

    query = f"""
        SELECT
            {time_bucket_sql} AS measurement_time,
            m.measurement_type,
            ROUND(AVG(m.measurement_value), 2) AS average_value
        FROM measurements m
        JOIN observations o
            ON m.observation_id = o.observation_id
        JOIN locations l
            ON o.location_id = l.location_id
        JOIN data_sources ds ON o.source_id = ds.source_id
        WHERE l.country_code = 'DE'
          AND m.measurement_type = ANY(%s)
          AND ds.source_name = ANY(%s)
          AND o.observed_at >= %s
          AND o.observed_at < %s
          AND m.measurement_value IS NOT NULL
          AND m.measurement_value::text
              NOT IN ('NaN', 'Infinity', '-Infinity')
          AND m.measurement_value BETWEEN 0 AND 1000
        GROUP BY
            {time_bucket_sql},
            m.measurement_type
        ORDER BY measurement_time;
    """

    with get_connection() as connection:
        return read_query_dataframe(
            query,
            connection,
            params=(list(types), list(sources), start_datetime, end_datetime)
        )


@st.cache_data(ttl=60)
def get_weather_pollution_comparison(start_datetime, end_datetime, types, sources):
    """Join hourly PM averages with location-specific historical weather."""
    query = """
        WITH hourly_pollution AS (
            SELECT
                o.location_id,
                DATE_TRUNC('hour', o.observed_at) AS observation_hour,
                m.measurement_type,
                AVG(m.measurement_value) AS average_pm,
                COUNT(*) AS pm_readings
            FROM measurements m
            JOIN observations o ON m.observation_id = o.observation_id
            JOIN locations l ON o.location_id = l.location_id
            JOIN data_sources ds ON o.source_id = ds.source_id
            WHERE m.measurement_type = ANY(%s)
              AND ds.source_name = ANY(%s)
              AND o.location_id IS NOT NULL
              AND l.country_code = 'DE'
              AND l.latitude BETWEEN 47 AND 56
              AND l.longitude BETWEEN 5 AND 16
              AND o.observed_at >= %s AND o.observed_at < %s
              AND m.measurement_value IS NOT NULL
              AND m.measurement_value::text NOT IN ('NaN', 'Infinity', '-Infinity')
              AND m.measurement_value BETWEEN 0 AND 1000
            GROUP BY o.location_id, DATE_TRUNC('hour', o.observed_at), m.measurement_type
        ),
        hourly_weather AS (
            SELECT
                w.location_id,
                DATE_TRUNC('hour', w.observed_at) AS observation_hour,
                AVG(w.temperature_2m) AS temperature_2m,
                AVG(w.relative_humidity_2m) AS relative_humidity_2m,
                AVG(w.wind_speed_10m) AS wind_speed_10m,
                AVG(w.surface_pressure) AS surface_pressure
            FROM weather_observations w
            JOIN data_sources weather_source ON w.source_id = weather_source.source_id
            JOIN locations l ON w.location_id = l.location_id
            WHERE weather_source.source_name = 'Open-Meteo Historical Weather'
              AND l.country_code = 'DE'
              AND l.latitude BETWEEN 47 AND 56
              AND l.longitude BETWEEN 5 AND 16
              AND w.observed_at >= %s AND w.observed_at < %s
            GROUP BY w.location_id, DATE_TRUNC('hour', w.observed_at)
        )
        SELECT
            p.location_id, p.observation_hour, p.measurement_type,
            ROUND(p.average_pm, 3) AS average_pm, p.pm_readings,
            ROUND(w.temperature_2m, 2) AS temperature_2m,
            ROUND(w.relative_humidity_2m, 2) AS relative_humidity_2m,
            ROUND(w.wind_speed_10m, 2) AS wind_speed_10m,
            ROUND(w.surface_pressure, 2) AS surface_pressure
        FROM hourly_pollution p
        INNER JOIN hourly_weather w
          ON p.location_id = w.location_id
         AND p.observation_hour = w.observation_hour
        ORDER BY p.observation_hour, p.location_id, p.measurement_type;
    """
    with get_connection() as connection:
        return read_query_dataframe(
            query, connection,
            params=(list(types), list(sources), start_datetime, end_datetime,
                    start_datetime, end_datetime)
        )


# =====================================================
# 4. DATA QUALITY FUNCTIONS
# =====================================================

@st.cache_data(ttl=60)
def get_quality_checks():

    query = """
        SELECT
            (
                SELECT COUNT(*)
                FROM measurements
                WHERE measurement_value IS NULL
                   OR measurement_value::text
                      IN ('NaN', 'Infinity', '-Infinity')
            ) AS missing_or_nonfinite_measurements,

            (
                SELECT COUNT(*)
                FROM measurements
                WHERE measurement_type IN ('P1', 'P2')
                  AND measurement_value IS NOT NULL
                  AND measurement_value::text NOT IN ('NaN', 'Infinity', '-Infinity')
                  AND (measurement_value < 0 OR measurement_value > 1000)
            ) AS pm_measurements_outside_review_range,

            (
                SELECT COUNT(*)
                FROM observations
                WHERE location_id IS NULL
            ) AS observations_without_location,

            (
                SELECT COUNT(*)
                FROM locations
                WHERE latitude < -90 OR latitude > 90
            ) AS invalid_latitudes,

            (
                SELECT COUNT(*)
                FROM locations
                WHERE longitude < -180 OR longitude > 180
            ) AS invalid_longitudes,

            (
                SELECT COUNT(*)
                FROM locations
                WHERE latitude = 0 AND longitude = 0
            ) AS placeholder_locations,

            (
                SELECT COUNT(*)
                FROM observations
                WHERE sampling_rate < 0
            ) AS negative_sampling_rates,

            (
                SELECT COUNT(*)
                FROM (
                    SELECT external_record_id, source_id
                    FROM observations
                    GROUP BY external_record_id, source_id
                    HAVING COUNT(*) > 1
                ) d
            ) AS duplicate_observation_groups,

            (
                SELECT COUNT(*)
                FROM (
                    SELECT observation_id, measurement_type
                    FROM measurements
                    GROUP BY observation_id, measurement_type
                    HAVING COUNT(*) > 1
                ) d
            ) AS duplicate_measurement_groups,

            (
                SELECT COUNT(*)
                FROM sensors
                WHERE sensor_type IS NULL
            ) AS sensors_without_type,

            (
                SELECT COUNT(*)
                FROM observations o
                JOIN sensors s
                    ON s.sensor_id = o.sensor_id
                WHERE o.source_id <> s.source_id
            ) AS source_mismatches,

            (
                SELECT COUNT(*)
                FROM locations
                WHERE country_code IS DISTINCT FROM 'DE'
            ) AS locations_outside_germany;
    """

    with get_connection() as connection:
        return read_query_dataframe(query, connection).iloc[0]


@st.cache_data(ttl=60)
def get_anomaly_summary():

    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE measurement_type = 'P1'
                  AND measurement_value > 1000
            ) AS high_p1_readings,

            COUNT(*) FILTER (
                WHERE measurement_type IN ('P1', 'P2')
                  AND measurement_value = 0
            ) AS zero_pm_readings,

            COUNT(*) FILTER (
                WHERE measurement_type = 'P1'
                  AND measurement_value = 1999.90
            ) AS repeated_high_value_count,

            COUNT(DISTINCT o.sensor_id) FILTER (
                WHERE measurement_type = 'P1'
                  AND measurement_value = 1999.90
            ) AS sensors_with_repeated_high_value

        FROM measurements m
        JOIN observations o
            ON m.observation_id = o.observation_id;
    """

    with get_connection() as connection:
        return read_query_dataframe(query, connection).iloc[0]


# =====================================================
# 5. RAW FILES & INGESTION REPORTS
# =====================================================

def get_raw_storage_info():

    if not RAW_DIR.exists():
        return 0, 0.0, "Not available"

    files = list(RAW_DIR.glob("*.json"))

    total_bytes = sum(
        file.stat().st_size for file in files
    )

    latest_file = (
        max(files, key=lambda f: f.stat().st_mtime).name
        if files else "Not available"
    )

    return (
        len(files),
        round(total_bytes / (1024 * 1024), 2),
        latest_file
    )


def get_latest_sensor_api_record_counts():
    """
    Count records in the latest saved raw API snapshot for each
    Sensor.Community version. Older snapshots are deliberately excluded
    so the same historical API responses are not counted repeatedly.
    """
    counts = {}

    if not RAW_DIR.exists():
        return counts

    for version in ("v1", "v2"):
        snapshots = sorted(
            RAW_DIR.glob(f"sensor_community_{version}_*.json")
        )

        if not snapshots:
            continue

        latest_snapshot = snapshots[-1]

        try:
            with open(latest_snapshot, "r", encoding="utf-8") as file:
                payload = json.load(file)

            if isinstance(payload, list):
                counts[version] = {
                    "records": len(payload),
                    "file": latest_snapshot.name
                }
        except (OSError, UnicodeError, json.JSONDecodeError):
            # Do not report a guessed count if the latest snapshot
            # cannot be read or is malformed.
            continue

    return counts


def get_ingestion_report():

    if not REPORT_DIR.exists():
        return None, "Report folder not found"

    reports = sorted(
        REPORT_DIR.glob("step3_ingestion_report_*.json"),
        key=lambda f: f.name,
        reverse=True
    )

    if not reports:
        return None, "No ingestion report found"

    try:

        with reports[0].open("r", encoding="utf-8-sig") as file:

            report = json.load(file)

        if not isinstance(report, dict):

            return None, "Invalid ingestion report structure"

        return report, reports[0].name

    except (OSError, UnicodeError, ValueError):

        return None, "Latest ingestion report could not be read"


def build_ingestion_report_view(report):

    columns = {
        "Processed": "processed",
        "New Observations": "observations",
        "New Measurements": "measurements",
        "Errors": "errors"
    }

    rows = []
    totals = {column: None for column in columns}
    quality_issues = None

    if not isinstance(report, dict):

        return rows, totals, quality_issues

    issues = report.get("issues")

    if isinstance(issues, list):

        quality_issues = len(issues)

    summary = report.get("summary")

    if not isinstance(summary, dict):

        return rows, totals, quality_issues

    for version, source in [
        ("v1", "Sensor.Community V1"),
        ("v2", "Sensor.Community V2")
    ]:

        counts = summary.get(version)

        if not isinstance(counts, dict) or not counts:

            continue

        row = {"Source": source}

        for column, field in columns.items():

            value = counts.get(field)

            row[column] = (
                value
                if type(value) is int and value >= 0
                else None
            )

        rows.append(row)

    for column in columns:

        values = [row[column] for row in rows]

        if len(values) == 2 and all(
            value is not None for value in values
        ):

            totals[column] = sum(values)

    return rows, totals, quality_issues


def format_report_count(value):

    return f"{value:,}" if value is not None else "N/A"


# =====================================================
# 6. DASHBOARD HEADER
# =====================================================

left, right = st.columns([4, 1])

with left:
    st.markdown(
        """
        <h1 style="color:var(--text-color); margin-bottom:0;">
            🌿 Air Quality Monitoring
        </h1>
        <p style="color:var(--text-color); opacity:.75;">
            Monitoring · Analytics · IoT Sensor Data Validation
        </p>
        """,
        unsafe_allow_html=True
    )

with right:
    database_status = st.empty()

st.divider()


# =====================================================
# 7. LOAD CORE DATA
# =====================================================

def refresh_dashboard_cache():
    """Clear cached database results before Streamlit reruns the app."""
    st.cache_data.clear()
    st.session_state["dashboard_refresh_pending"] = True


refresh_pending = st.session_state.get("dashboard_refresh_pending", False)

try:
    loading_message = (
        "Refreshing dashboard data from PostgreSQL..."
        if refresh_pending
        else "Loading dashboard data from PostgreSQL..."
    )

    with st.spinner(loading_message):
        overview = get_database_overview()
        quality = get_quality_checks()
        anomalies = get_anomaly_summary()
        bounds = get_date_bounds()

    database_status.markdown(
        '<div class="database-status">Database data loaded</div>',
        unsafe_allow_html=True
    )

    if refresh_pending:
        st.sidebar.success("Dashboard refreshed successfully.")
        st.session_state.pop("dashboard_refresh_pending", None)

except Exception as error:
    st.error("Unable to load data from PostgreSQL.")
    st.exception(error)
    st.stop()


# =====================================================
# 8. SIDEBAR FILTERS
# =====================================================

st.sidebar.title("Dashboard Filters")

st.sidebar.caption(
    "Explore measurements using the filters below."
)
st.sidebar.caption(
    "Choose the observation date and time range to view stored historical readings."
)


if pd.isna(bounds["min_datetime"]) or pd.isna(bounds["max_datetime"]):
    st.warning("No P1 or P2 data is available.")
    st.stop()

min_datetime = pd.Timestamp(bounds["min_datetime"]).floor("min").to_pydatetime()
max_datetime = pd.Timestamp(bounds["max_datetime"]).floor("min").to_pydatetime()

default_start = max(
    min_datetime,
    max_datetime - timedelta(days=7)
)

start_datetime = st.sidebar.datetime_input(
    "Start Date & Time",
    value=default_start,
    min_value=min_datetime,
    max_value=max_datetime,
    key="dashboard_start_datetime"
)

end_datetime = st.sidebar.datetime_input(
    "End Date & Time",
    value=max_datetime,
    min_value=min_datetime,
    max_value=max_datetime,
    key="dashboard_end_datetime"
)

start_datetime = start_datetime.replace(second=0, microsecond=0)
end_datetime = end_datetime.replace(second=0, microsecond=0)

if start_datetime > end_datetime:
    st.sidebar.error("The start date/time must not be later than the end date/time.")
    st.stop()

analysis_end = end_datetime + timedelta(minutes=1)

source_choice = st.sidebar.selectbox(
    "Data Source",
    options=[
        "Sensor.Community V1",
        "Sensor.Community V2",
        "All Sources"
    ],
    index=0
)

selected_sources = (
    ["Sensor.Community V1", "Sensor.Community V2"]
    if source_choice == "All Sources"
    else [source_choice]
)

selected_types = st.sidebar.multiselect(
    "Measurement Type",
    options=["P1", "P2"],
    default=["P1", "P2"],
    format_func=lambda x: {
        "P1": "PM10 (P1)",
        "P2": "PM2.5 (P2)"
    }[x]
)

if not selected_types:
    st.warning("Please select at least one measurement type.")
    st.stop()

st.sidebar.divider()

st.sidebar.button(
    "Refresh Dashboard",
    on_click=refresh_dashboard_cache,
    width="stretch",
    key="dashboard_refresh_button"
)

st.sidebar.markdown(
    '<div class="sidebar-fixed-note">Data Scope: Germany (DE)<br>Source: PostgreSQL</div>',
    unsafe_allow_html=True
)


# =====================================================
# 9. DATABASE OVERVIEW
# =====================================================

st.subheader("Database Overview")

st.caption(
    "Current records stored in the PostgreSQL database."
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Observations",
    f"{overview['total_observations']:,}"
)

c2.metric(
    "Measurements",
    f"{overview['total_measurements']:,}"
)

c3.metric(
    "Sensors",
    f"{overview['total_sensors']:,}"
)

c4.metric(
    "Locations",
    f"{overview['total_locations']:,}"
)

if pd.notna(overview["latest_observation"]):
    st.caption(
        f"Latest observation: {overview['latest_observation']} (UTC)"
    )

cross_source_overlap = int(overview["cross_source_overlap_groups"])
if cross_source_overlap:
    st.warning(
        f"Cross-source overlap detected: {cross_source_overlap:,} observation identity "
        "groups appear in more than one source. Raw source records are retained; "
        "dashboard totals are source-record totals and should not be interpreted "
        "as unique physical events until a documented source-priority policy is approved."
    )

st.divider()


# =====================================================
# 10. AIR QUALITY ANALYSIS
# =====================================================

st.subheader("Air Quality Analysis")

st.caption(
    f"Selected period (UTC): {start_datetime:%Y-%m-%d %H:%M} to {end_datetime:%Y-%m-%d %H:%M} | Source: {source_choice}"
)

st.caption(
    "Analysis includes PM readings from 0 to 1000 µg/m³. "
    "Readings outside this project review range remain stored and appear in Data Quality. "
    "Date limits cover the full available PM period across sources. The selected end minute is included in full."
)

if source_choice == "All Sources":

    st.warning(
        "Combined-source analysis counts source records separately. "
        "Overlapping observations may influence averages and counts; "
        "these are not deduplicated physical events."
    )

try:
    summary = get_measurement_summary(
        start_datetime,
        analysis_end,
        selected_types,
        selected_sources
    )

    time_data = get_time_series(
        start_datetime,
        analysis_end,
        selected_types,
        selected_sources
    )

except Exception as error:
    st.error("Unable to load measurement analysis.")
    st.exception(error)
    st.stop()


if summary.empty:

    st.warning("No measurements found for these filters.")

else:

    total_filtered = int(summary["total_records"].sum())

    # PM10 and PM2.5 are different particle fractions. Never combine their
    # averages into one physically misleading "Overall Average".
    average_values = {
        row["measurement_type"]: float(row["average_value"])
        for _, row in summary.iterrows()
    }

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filtered Measurements", f"{total_filtered:,}")
    m2.metric(
        "PM10 Average (µg/m³)",
        f"{average_values['P1']:.2f}" if "P1" in average_values else "N/A"
    )
    m3.metric(
        "PM2.5 Average (µg/m³)",
        f"{average_values['P2']:.2f}" if "P2" in average_values else "N/A"
    )
    m4.metric("Pollutant Types", len(summary))

    chart1, chart2 = st.columns(2)

    with chart1:

        st.markdown("#### Measurement Trends")

        if time_data.empty:
            st.info("No time-series data available for the selected filters.")

        else:
            if (analysis_end - start_datetime) <= timedelta(hours=24):
                st.caption("Trend resolution: 15-minute averages")
                x_axis_interval = 15 * 60 * 1000
            else:
                st.caption("Trend resolution: hourly averages")
                x_axis_interval = 60 * 60 * 1000

            if time_data["measurement_time"].nunique() == 1:
                st.info(
                    "Only one time interval contains measurements in this "
                    "selection. A single point is shown because there are "
                    "not enough distinct time intervals to draw a trend line."
                )

            # Reindex each pollutant onto a complete time grid. Missing
            # intervals remain NaN, so Plotly leaves visible gaps instead of
            # drawing a continuous line across periods without observations.
            freq = "15min" if (analysis_end - start_datetime) <= timedelta(hours=24) else "1h"
            complete_times = pd.date_range(
                start=pd.Timestamp(start_datetime).floor(freq),
                end=pd.Timestamp(end_datetime).floor(freq),
                freq=freq
            )
            gap_frames = []
            for pollutant in selected_types:
                pollutant_frame = (
                    time_data[time_data["measurement_type"] == pollutant]
                    .set_index("measurement_time")
                    .reindex(complete_times)
                    .rename_axis("measurement_time")
                    .reset_index()
                )
                pollutant_frame["measurement_type"] = pollutant
                gap_frames.append(pollutant_frame)
            plot_time_data = pd.concat(gap_frames, ignore_index=True) if gap_frames else time_data

            line_fig = px.line(
                plot_time_data,
                x="measurement_time",
                y="average_value",
                color="measurement_type",
                markers=True,
                color_discrete_map={
                    "P1": GREEN,
                    "P2": GOLD
                },
                labels={
                    "measurement_time": "Observation Time (UTC)",
                    "average_value": "Average Concentration (µg/m³)",
                    "measurement_type": "Pollutant"
                },
                template="plotly_white"
            )

            st.caption(
                "Gaps indicate intervals without available measurements."
            )

            line_fig.update_traces(connectgaps=False)
            line_fig.update_layout(
                height=390,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(size=12, color="#263B31"),
                margin=dict(l=20, r=20, t=55, b=20),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="left",
                    x=0,
                    title_text=""
                )
            )

            line_fig.update_xaxes(
                showgrid=True,
                gridcolor="rgba(128,128,128,0.22)",
                nticks=5,
                tickformat="%d %b\n%H:%M",
                hoverformat="%Y-%m-%d %H:%M"
            )

            line_fig.update_yaxes(
                showgrid=True,
                gridcolor="rgba(128,128,128,0.22)"
            )

            st.plotly_chart(
                line_fig,
                width="stretch",
                theme=None
            )

    with chart2:

        st.markdown("#### Average Pollutant Comparison")

        bar_fig = px.bar(
            summary,
            x="measurement_type",
            y="average_value",
            color="measurement_type",
            text="average_value",
            color_discrete_map={
                "P1": GREEN,
                "P2": GOLD
            },
            labels={
                "measurement_type": "Pollutant",
                "average_value": "Average Concentration (µg/m³)"
            },
            template="plotly_white"
        )

        bar_fig.update_traces(
            texttemplate="%{text:.2f}",
            textposition="outside"
        )

        bar_fig.update_layout(
            height=390,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(size=12, color="#263B31"),
            showlegend=False,
            margin=dict(l=20, r=20, t=30, b=20)
        )

        bar_fig.update_yaxes(
            showgrid=True,
            gridcolor="rgba(128,128,128,0.22)"
        )

        st.plotly_chart(
            bar_fig,
            width="stretch",
            theme=None
        )

    st.caption(
        "Concentration unit: µg/m³. PM10 and PM2.5 averages are reported separately; "
        "they are not combined into a single overall average."
    )

    st.markdown("#### Measurement Statistics")

    display_summary = summary.rename(
        columns={
            "measurement_type": "Measurement Type",
            "total_records": "Total Records",
            "average_value": "Average",
            "minimum_value": "Minimum",
            "maximum_value": "Maximum"
        }
    )

    st.dataframe(
        display_summary,
        width="stretch",
        hide_index=True
    )

st.divider()


# =====================================================
# 10A. WEATHER & AIR QUALITY COMPARISON
# =====================================================

st.subheader("Weather & Air Quality Comparison")
st.caption(
    "Hourly PM readings are matched with historical weather for the same location and hour. "
    "Weather values are Open-Meteo Historical Forecast data, not direct measurements from the air-quality sensors."
)

weather_query_failed = False
try:
    weather_comparison = get_weather_pollution_comparison(
        start_datetime, analysis_end, selected_types, selected_sources
    )
except Exception as error:
    weather_query_failed = True
    weather_comparison = pd.DataFrame()
    st.error("Unable to load the weather and air-quality comparison because the database query failed.")
    st.exception(error)

if not weather_query_failed and weather_comparison.empty:
    st.info(
        "The query completed successfully, but no matching PM and historical-weather records were found for the selected filters. "
        "The comparison requires both datasets at the same location and hour, within the historical-weather coverage area and period."
    )
elif not weather_query_failed:
    matched_hours = weather_comparison[["location_id", "observation_hour"]].drop_duplicates().shape[0]
    matched_locations = weather_comparison["location_id"].nunique()
    wc1, wc2, wc3 = st.columns(3)
    wc1.metric("Matched Location-Hours", f"{matched_hours:,}")
    wc2.metric("Matched Locations", f"{matched_locations:,}")
    wc3.metric("Matched PM Records", f"{int(weather_comparison['pm_readings'].sum()):,}")

    hourly_weather_view = (
        weather_comparison.groupby(
            ["observation_hour", "measurement_type"],
            as_index=False
        )
        .agg(
            average_pm=("average_pm", "mean"),
            temperature_2m=("temperature_2m", "mean"),
            relative_humidity_2m=("relative_humidity_2m", "mean"),
            wind_speed_10m=("wind_speed_10m", "mean"),
            surface_pressure=("surface_pressure", "mean"),
            locations=("location_id", "nunique")
        )
    )

    st.markdown("#### Hourly Pollution and Weather Trends")

    pollutant_to_show = st.selectbox(
        "Pollutant for weather comparison",
        options=selected_types,
        format_func=lambda x: {"P1": "PM10 (P1)", "P2": "PM2.5 (P2)"}[x],
        key="weather_comparison_pollutant"
    )

    pollutant_weather = hourly_weather_view[
        hourly_weather_view["measurement_type"] == pollutant_to_show
    ].copy()

    if pollutant_weather.empty:
        st.info(
            "No matched weather and pollution records are available "
            "for the selected pollutant and time range."
        )
    else:
        # Build a complete hourly timeline. Missing hours remain NaN,
        # allowing Plotly to display real gaps instead of connecting across them.
        complete_weather_hours = pd.date_range(
            start=pd.Timestamp(start_datetime).floor("h"),
            end=pd.Timestamp(end_datetime).floor("h"),
            freq="h"
        )

        pollutant_weather = (
            pollutant_weather
            .set_index("observation_hour")
            .reindex(complete_weather_hours)
            .rename_axis("observation_hour")
            .reset_index()
        )

        trend_left, trend_right = st.columns(2)

        with trend_left:
            pm_weather_fig = px.line(
                pollutant_weather,
                x="observation_hour",
                y="average_pm",
                markers=True,
                labels={
                    "observation_hour": "Observation Time (UTC)",
                    "average_pm": "Average PM (µg/m³)"
                },
                title="Hourly Average PM Concentration",
                template="plotly_white"
            )

            pm_weather_fig.update_traces(connectgaps=False)
            pm_weather_fig.update_layout(
                height=350,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)"
            )

            st.plotly_chart(
                pm_weather_fig,
                width="stretch",
                theme=None
            )

        with trend_right:
            weather_variable = st.selectbox(
                "Weather variable",
                options=[
                    "temperature_2m",
                    "relative_humidity_2m",
                    "wind_speed_10m",
                    "surface_pressure"
                ],
                format_func=lambda x: {
                    "temperature_2m": "Temperature (°C)",
                    "relative_humidity_2m": "Relative Humidity (%)",
                    "wind_speed_10m": "Wind Speed (km/h)",
                    "surface_pressure": "Surface Pressure (hPa)"
                }[x],
                key="weather_variable_selector"
            )

            weather_labels = {
                "temperature_2m": "Temperature (°C)",
                "relative_humidity_2m": "Relative Humidity (%)",
                "wind_speed_10m": "Wind Speed (km/h)",
                "surface_pressure": "Surface Pressure (hPa)"
            }

            weather_trend_fig = px.line(
                pollutant_weather,
                x="observation_hour",
                y=weather_variable,
                markers=True,
                labels={
                    "observation_hour": "Observation Time (UTC)",
                    weather_variable: weather_labels[weather_variable]
                },
                title=f"Hourly {weather_labels[weather_variable]}",
                template="plotly_white"
            )

            weather_trend_fig.update_traces(connectgaps=False)
            weather_trend_fig.update_layout(
                height=350,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)"
            )

            st.plotly_chart(
                weather_trend_fig,
                width="stretch",
                theme=None
            )

    st.markdown("#### Descriptive PM–Weather Correlations")
    correlation_variables = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "surface_pressure"]
    correlation_rows = []
    for pollutant, group in weather_comparison.groupby("measurement_type"):
        for variable in correlation_variables:
            valid_pairs = group[["average_pm", variable]].apply(
                pd.to_numeric, errors="coerce"
            ).dropna()

            # A minimum sample threshold prevents presenting highly unstable
            # correlations calculated from only a handful of matched records.
            # It is a reporting safeguard, not a claim of statistical significance.
            if (
                len(valid_pairs) >= 30
                and valid_pairs["average_pm"].nunique() > 1
                and valid_pairs[variable].nunique() > 1
            ):
                correlation = valid_pairs["average_pm"].corr(
                    valid_pairs[variable], method="pearson"
                )
            else:
                correlation = float("nan")

            correlation_rows.append({
                "Pollutant": {"P1": "PM10", "P2": "PM2.5"}.get(pollutant, pollutant),
                "Weather Variable": weather_labels[variable],
                "Pearson Correlation": round(correlation, 3) if pd.notna(correlation) else "N/A (insufficient or constant data)",
                "Matched Location-Hour Samples": len(valid_pairs)
            })
    st.dataframe(pd.DataFrame(correlation_rows), width="stretch", hide_index=True)
    st.caption(
        "Correlation is descriptive and does not establish causation. A coefficient is shown only when at least 30 valid matched location-hour pairs are available and both variables vary. "
        "This threshold is a minimum reporting safeguard, not proof of statistical significance. "
        "Hourly trend values are unweighted averages across matched locations; correlation samples retain location-hour records, which may be repeated within the same locations and are not statistically independent."
    )

    with st.expander("View matched weather–pollution records"):
        st.dataframe(weather_comparison, width="stretch", hide_index=True)


# Open-Meteo data attribution and license.
st.caption(
    "Weather data by [Open-Meteo.com](https://open-meteo.com/). "
    "Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)."
)



# =====================================================
# 11. DATA INGESTION & STORAGE
# =====================================================

st.subheader("Data Ingestion & Storage")

st.caption(
    "Raw data snapshots and the latest available ingestion report."
)

file_count, storage_mb, latest_file = get_raw_storage_info()

report, report_name = get_ingestion_report()

r1, r2, r3 = st.columns(3)

r1.metric("Raw Snapshot Files", f"{file_count:,}")
r2.metric("Raw Storage Size", f"{storage_mb:.2f} MB")
r3.metric(
    "Database Measurements",
    f"{overview['total_measurements']:,}"
)

st.caption(f"Latest raw file: {latest_file}")

rows, totals, quality_issues = build_ingestion_report_view(report)

processed_records = totals["Processed"]

st.markdown("#### Latest Ingestion Report")

if report is not None:

    st.caption(f"Report file: {report_name}")

else:

    st.warning(report_name)

if rows:

    report_table = pd.DataFrame(rows)

    for column in [
        "Processed",
        "New Observations",
        "New Measurements",
        "Errors"
    ]:

        report_table[column] = report_table[column].astype("Int64")

    st.dataframe(
        report_table,
        width="stretch",
        hide_index=True
    )

i1, i2, i3, i4, i5 = st.columns(5)

i1.metric(
    "Processed Records",
    format_report_count(processed_records)
)

i2.metric(
    "New Observations",
    format_report_count(totals["New Observations"])
)

i3.metric(
    "New Measurements",
    format_report_count(totals["New Measurements"])
)

i4.metric(
    "Insertion Errors",
    format_report_count(totals["Errors"])
)

i5.metric(
    "Quality Issues",
    format_report_count(quality_issues)
)

if report is not None and (
    any(value is None for value in totals.values())
    or quality_issues is None
):

    st.warning(
        "The latest ingestion report is incomplete. "
        "Unavailable counts are shown as N/A."
    )

st.caption(
    "Insertion errors and recorded data quality issues are separate "
    "metrics from the latest ingestion report, not historical totals."
)

api_record_counts = get_latest_sensor_api_record_counts()

api_v1_records = api_record_counts.get("v1", {}).get("records")
api_v2_records = api_record_counts.get("v2", {}).get("records")

if api_v1_records is not None and api_v2_records is not None:
    api_total_records = api_v1_records + api_v2_records
    api_count_text = (
        f"The latest Sensor.Community API snapshots returned "
        f"<strong>{api_total_records:,}</strong> records in total "
        f"(<strong>V1: {api_v1_records:,}</strong>; "
        f"<strong>V2: {api_v2_records:,}</strong>)."
    )
elif api_v1_records is not None or api_v2_records is not None:
    available_count = (
        api_v1_records if api_v1_records is not None else api_v2_records
    )
    available_version = "V1" if api_v1_records is not None else "V2"
    api_count_text = (
        f"The latest available Sensor.Community {available_version} "
        f"API snapshot returned <strong>{available_count:,}</strong> records. "
        "A complete V1/V2 total is unavailable because one snapshot could not be read."
    )
else:
    api_count_text = (
        "The latest Sensor.Community API record count is unavailable "
        "because the raw V1/V2 snapshots could not be read."
    )

st.markdown(
    f"""
    <div class="report-panel">
        <strong>Metric interpretation</strong><br>
        {api_count_text}<br>
        Processed Records in the latest report:
        <strong>{format_report_count(processed_records)}</strong>.
        This metric represents records handled within the Germany (DE)
        scope, when available. Raw API counts and report counts may
        originate from different collection cycles.
        Raw snapshot file count and storage size are reported separately.
    </div>
    """,
    unsafe_allow_html=True
)

st.divider()


# =====================================================
# 12. DATA QUALITY & VALIDATION
# =====================================================

st.subheader("Data Quality & Validation")

st.caption(
    "Database-wide validation checks from PostgreSQL. Results are cached for up to 60 seconds between query calls. Use Refresh Dashboard to reload the data."
)

quality_items = [
    (
        "Missing / Non-finite Measurements",
        quality.get("missing_or_nonfinite_measurements", 0)
    ),
    (
        "PM Measurements Outside Review Range (<0 or >1000)",
        quality.get("pm_measurements_outside_review_range", 0)
    ),
    (
        "Observations Without Location",
        quality["observations_without_location"]
    ),
    (
        "Invalid Latitudes",
        quality["invalid_latitudes"]
    ),
    (
        "Invalid Longitudes",
        quality["invalid_longitudes"]
    ),
    (
        "Placeholder Locations (0,0)",
        quality["placeholder_locations"]
    ),
    (
        "Negative Sampling Rates",
        quality["negative_sampling_rates"]
    ),
    (
        "Duplicate Observation Groups",
        quality["duplicate_observation_groups"]
    ),
    (
        "Duplicate Measurement Groups",
        quality["duplicate_measurement_groups"]
    ),
    (
        "Sensors Without Type",
        quality["sensors_without_type"]
    ),
    (
        "Source Mismatches",
        quality["source_mismatches"]
    ),
    (
        "Locations Outside Germany",
        quality["locations_outside_germany"]
    )
]

quality_table = pd.DataFrame(
    quality_items,
    columns=["Validation Check", "Issue Count"]
)

quality_table["Status"] = quality_table["Issue Count"].apply(
    lambda x: "PASS" if x == 0 else "REVIEW"
)

passed = int(
    (quality_table["Status"] == "PASS").sum()
)

review = int(
    (quality_table["Status"] == "REVIEW").sum()
)

q1, q2, q3 = st.columns(3)

q1.metric("Validation Checks", len(quality_table))
q2.metric("Passed Checks", passed)
q3.metric("Checks Requiring Review", review)

def quality_status_style(value):

    if value == "PASS":

        return "color: #216B45; font-weight: bold"

    return "color: #A45F00; font-weight: bold"


styled_quality_table = quality_table.style.map(
    quality_status_style,
    subset=["Status"]
)

st.dataframe(
    styled_quality_table,
    width="stretch",
    height=465,
    hide_index=True
)

st.markdown("#### Potential Measurement Anomalies")

a1, a2, a3 = st.columns(3)

a1.metric(
    "High P1 Readings (>1000)",
    f"{int(anomalies['high_p1_readings']):,}"
)

a2.metric(
    "Zero PM Readings",
    f"{int(anomalies['zero_pm_readings']):,}"
)

a3.metric(
    "Sensors with 1999.90",
    f"{int(anomalies['sensors_with_repeated_high_value']):,}"
)

st.caption(
    f"Repeated P1 readings at 1999.90: "
    f"{int(anomalies['repeated_high_value_count']):,}. "
    "These are potential anomalies requiring investigation, "
    "not confirmed invalid measurements."
)

st.divider()


# =====================================================
# 13. PROJECT INFORMATION
# =====================================================

with st.expander("About This Project"):

    st.markdown(
        """
        **Project:** Air Quality Monitoring, Analysis, and IoT
        Sensor Data Validation System

        **Database:** PostgreSQL

        **Dashboard:** Streamlit

        **Visualization:** Plotly

        **Data Scope:** Germany (DE)

        **Primary Measurements:**
        - P1: PM10
        - P2: PM2.5

        **Project Pipeline:**
        - Step 3: Automated Data Ingestion
        - Step 4: Data Transformation and Validation
        - Step 5: Data Serving and Visualization
        """
    )


# =====================================================
# 14. FOOTER
# =====================================================

st.markdown(
    """
    <div class="dashboard-footer">
        Air Quality Monitoring & IoT Sensor Data Validation
        <br>
        PostgreSQL · Streamlit · Plotly
    </div>
    """,
    unsafe_allow_html=True
)
