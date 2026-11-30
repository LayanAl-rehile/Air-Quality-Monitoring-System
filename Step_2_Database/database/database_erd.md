
# Air Quality Monitoring System - Database ERD

This diagram shows the database tables and their relationships.

```mermaid
erDiagram

    DATA_SOURCES {
        int source_id PK
        varchar source_name
        varchar api_version
    }

    LOCATIONS {
        int location_id PK
        decimal latitude
        decimal longitude
        decimal altitude
        varchar country_code
    }

    SENSORS {
        int sensor_id PK
        bigint external_sensor_id
        varchar sensor_type
        varchar manufacturer
        int location_id FK
        int source_id FK
    }

    OBSERVATIONS {
        bigint observation_id PK
        bigint external_record_id
        int sensor_id FK
        int source_id FK
        timestamp observed_at
        decimal sampling_rate
        int location_id FK
    }

    MEASUREMENTS {
        bigint measurement_id PK
        bigint observation_id FK
        varchar measurement_type
        decimal measurement_value
    }

    WEATHER_OBSERVATIONS {
        bigint weather_id PK
        int location_id FK
        int source_id FK
        timestamp observed_at
        decimal temperature_2m
        decimal relative_humidity_2m
        decimal wind_speed_10m
        decimal surface_pressure
    }

    DATA_SOURCES ||--o{ SENSORS : provides
    DATA_SOURCES ||--o{ OBSERVATIONS : identifies
    DATA_SOURCES ||--o{ WEATHER_OBSERVATIONS : provides

    LOCATIONS ||--o{ SENSORS : contains
    LOCATIONS |o--o{ OBSERVATIONS : records
    LOCATIONS ||--o{ WEATHER_OBSERVATIONS : records

    SENSORS ||--o{ OBSERVATIONS : produces
    OBSERVATIONS ||--o{ MEASUREMENTS : contains
```
