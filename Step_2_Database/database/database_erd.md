
# Air Quality Monitoring System - Database ERD

This diagram illustrates the structure of the PostgreSQL database, including its six tables, primary keys, foreign keys, and eight relationships. It is based on the implemented database schema (schema.sql).

```mermaid
erDiagram

    data_sources {
        SERIAL source_id PK
        VARCHAR_100 source_name "NOT NULL UNIQUE"
        VARCHAR_20 api_version
    }

    locations {
        SERIAL location_id PK
        NUMERIC_10_6 latitude "NOT NULL"
        NUMERIC_10_6 longitude "NOT NULL"
        NUMERIC_10_2 altitude
        VARCHAR_10 country_code
    }

    sensors {
        SERIAL sensor_id PK
        BIGINT external_sensor_id "NOT NULL"
        VARCHAR_100 sensor_type
        VARCHAR_100 manufacturer
        INTEGER location_id FK "OPTIONAL"
        INTEGER source_id FK "NOT NULL"
    }

    observations {
        BIGSERIAL observation_id PK
        BIGINT external_record_id "NOT NULL"
        INTEGER sensor_id FK "NOT NULL"
        INTEGER source_id FK "NOT NULL"
        TIMESTAMP observed_at "NOT NULL"
        NUMERIC sampling_rate
        INTEGER location_id FK "OPTIONAL"
    }

    measurements {
        BIGSERIAL measurement_id PK
        BIGINT observation_id FK "NOT NULL"
        VARCHAR_50 measurement_type "NOT NULL"
        NUMERIC measurement_value
    }

    weather_observations {
        BIGSERIAL weather_id PK
        INTEGER location_id FK "NOT NULL"
        INTEGER source_id FK "NOT NULL"
        TIMESTAMP observed_at "NOT NULL"
        NUMERIC temperature_2m
        NUMERIC relative_humidity_2m
        NUMERIC wind_speed_10m
        NUMERIC surface_pressure
    }

    locations o|--o{ sensors : has
    data_sources ||--o{ sensors : provides

    sensors ||--o{ observations : records
    data_sources ||--o{ observations : provides
    locations o|--o{ observations : associated_with

    observations ||--o{ measurements : contains

    locations ||--o{ weather_observations : has
    data_sources ||--o{ weather_observations : provides
```
