
-- 1. Store the data sources
CREATE TABLE data_sources (
    source_id SERIAL PRIMARY KEY,
    source_name VARCHAR(100) NOT NULL UNIQUE,
    api_version VARCHAR(20)
);

-- 2. Store geographic locations
CREATE TABLE locations (
    location_id SERIAL PRIMARY KEY,
    latitude NUMERIC(10, 6) NOT NULL,
    longitude NUMERIC(10, 6) NOT NULL,
    altitude NUMERIC(10, 2),
    country_code VARCHAR(10)
);

-- 3. Store sensor information
CREATE TABLE sensors (
    sensor_id SERIAL PRIMARY KEY,
    external_sensor_id BIGINT NOT NULL,
    sensor_type VARCHAR(100),
    manufacturer VARCHAR(100),
    location_id INTEGER REFERENCES locations(location_id),
    source_id INTEGER NOT NULL REFERENCES data_sources(source_id),
    UNIQUE (external_sensor_id, source_id)
);

-- 4. Store sensor observations
CREATE TABLE observations (
    observation_id BIGSERIAL PRIMARY KEY,
    external_record_id BIGINT NOT NULL,
    sensor_id INTEGER NOT NULL REFERENCES sensors(sensor_id),
    source_id INTEGER NOT NULL REFERENCES data_sources(source_id),
    observed_at TIMESTAMP NOT NULL,
    sampling_rate NUMERIC,
    location_id INTEGER REFERENCES locations(location_id),
    UNIQUE (external_record_id, source_id)
);

-- 5. Store individual measurements
CREATE TABLE measurements (
    measurement_id BIGSERIAL PRIMARY KEY,
    observation_id BIGINT NOT NULL
        REFERENCES observations(observation_id),
    measurement_type VARCHAR(50) NOT NULL,
    measurement_value NUMERIC,
    UNIQUE (observation_id, measurement_type)
);

-- 6. Store weather observations
CREATE TABLE weather_observations (
    weather_id BIGSERIAL PRIMARY KEY,
    location_id INTEGER NOT NULL REFERENCES locations(location_id),
    source_id INTEGER NOT NULL REFERENCES data_sources(source_id),
    observed_at TIMESTAMP NOT NULL,
    temperature_2m NUMERIC,
    relative_humidity_2m NUMERIC,
    wind_speed_10m NUMERIC,
    surface_pressure NUMERIC,
    UNIQUE (location_id, source_id, observed_at)
);
