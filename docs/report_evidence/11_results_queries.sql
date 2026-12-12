\echo '--- A. Observation period and snapshot count'
SELECT ds.source_name, min(observed_at), max(observed_at), count(*) obs, count(DISTINCT date_trunc('hour',observed_at)) hours_with_data FROM observations o JOIN data_sources ds USING(source_id) GROUP BY 1;
\echo '--- B. PM stats DE, full period, 0-1000, by source'
SELECT ds.source_name, m.measurement_type, count(*), round(avg(m.measurement_value),2) mean, round(percentile_cont(0.5) WITHIN GROUP (ORDER BY m.measurement_value)::numeric,2) median
FROM measurements m JOIN observations o USING(observation_id) JOIN locations l USING(location_id) JOIN data_sources ds ON ds.source_id=o.source_id
WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND m.measurement_value BETWEEN 0 AND 1000 GROUP BY 1,2 ORDER BY 1,2;
\echo '--- C. Same, excluding observations whose P1 or P2 is outside 0-1000 (saturation-aware)'
WITH bad AS (SELECT DISTINCT observation_id FROM measurements WHERE measurement_type IN ('P1','P2') AND (measurement_value<0 OR measurement_value>1000))
SELECT ds.source_name, m.measurement_type, count(*), round(avg(m.measurement_value),2) mean, round(percentile_cont(0.5) WITHIN GROUP (ORDER BY m.measurement_value)::numeric,2) median
FROM measurements m JOIN observations o USING(observation_id) JOIN locations l USING(location_id) JOIN data_sources ds ON ds.source_id=o.source_id
WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND m.measurement_value BETWEEN 0 AND 1000 AND o.observation_id NOT IN (SELECT observation_id FROM bad) GROUP BY 1,2 ORDER BY 1,2;
\echo '--- D. P2=999.90 count, full DE'
SELECT count(*) FROM measurements m JOIN observations o USING(observation_id) JOIN locations l USING(location_id) WHERE l.country_code='DE' AND m.measurement_type='P2' AND m.measurement_value=999.90;
\echo '--- E. Weather rows by source'
SELECT ds.source_name, count(*), min(observed_at), max(observed_at) FROM weather_observations w JOIN data_sources ds USING(source_id) GROUP BY 1;
\echo '--- F. Full-period PM-weather correlations (DE, V1+V2, saturation-aware, location-hour)'
WITH bad AS (SELECT DISTINCT observation_id FROM measurements WHERE measurement_type IN ('P1','P2') AND (measurement_value<0 OR measurement_value>1000)),
hp AS (SELECT o.location_id, DATE_TRUNC('hour',o.observed_at) h, m.measurement_type t, AVG(m.measurement_value) pm FROM measurements m JOIN observations o USING(observation_id) JOIN locations l USING(location_id)
 WHERE m.measurement_type IN ('P1','P2') AND l.country_code='DE' AND l.latitude BETWEEN 47 AND 56 AND l.longitude BETWEEN 5 AND 16 AND m.measurement_value BETWEEN 0 AND 1000 AND o.observation_id NOT IN (SELECT observation_id FROM bad) GROUP BY 1,2,3),
hw AS (SELECT w.location_id, DATE_TRUNC('hour',w.observed_at) h, AVG(temperature_2m) t2, AVG(relative_humidity_2m) rh, AVG(wind_speed_10m) ws, AVG(surface_pressure) sp FROM weather_observations w JOIN data_sources s USING(source_id) WHERE s.source_name='Open-Meteo Historical Weather' GROUP BY 1,2)
SELECT t, count(*) n, count(DISTINCT h) hours, round(corr(pm,t2)::numeric,3) temp, round(corr(pm,rh)::numeric,3) rh, round(corr(pm,ws)::numeric,3) wind, round(corr(pm,sp)::numeric,3) pres FROM hp JOIN hw USING(location_id,h) GROUP BY 1;
