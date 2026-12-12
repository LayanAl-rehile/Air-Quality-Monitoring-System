\set s '2026-12-08 00:00'
\set e '2026-12-09 00:00'
CREATE TEMP TABLE wc AS
WITH hourly_pollution AS (
  SELECT o.location_id, DATE_TRUNC('hour', o.observed_at) AS observation_hour, m.measurement_type,
         AVG(m.measurement_value) AS average_pm, COUNT(*) AS pm_readings
  FROM measurements m JOIN observations o ON m.observation_id=o.observation_id
  JOIN locations l ON o.location_id=l.location_id JOIN data_sources ds ON o.source_id=ds.source_id
  WHERE m.measurement_type = ANY(ARRAY['P1','P2']) AND ds.source_name = ANY(ARRAY['Sensor.Community V1'])
    AND o.location_id IS NOT NULL AND l.country_code='DE' AND l.latitude BETWEEN 47 AND 56 AND l.longitude BETWEEN 5 AND 16
    AND o.observed_at >= :'s' AND o.observed_at < :'e'
    AND m.measurement_value IS NOT NULL AND m.measurement_value::text NOT IN ('NaN','Infinity','-Infinity')
    AND m.measurement_value BETWEEN 0 AND 1000
  GROUP BY 1,2,3),
hourly_weather AS (
  SELECT w.location_id, DATE_TRUNC('hour', w.observed_at) AS observation_hour
  FROM weather_observations w JOIN data_sources ws ON w.source_id=ws.source_id JOIN locations l ON w.location_id=l.location_id
  WHERE ws.source_name='Open-Meteo Historical Weather' AND l.country_code='DE' AND l.latitude BETWEEN 47 AND 56 AND l.longitude BETWEEN 5 AND 16
    AND w.observed_at >= :'s' AND w.observed_at < :'e'
  GROUP BY 1,2)
SELECT p.* FROM hourly_pollution p JOIN hourly_weather w ON p.location_id=w.location_id AND p.observation_hour=w.observation_hour;

\echo '--- A. Dashboard KPIs recomputed'
SELECT (SELECT COUNT(*) FROM (SELECT DISTINCT location_id, observation_hour FROM wc) x) AS matched_location_hours,
       COUNT(DISTINCT location_id) AS matched_locations, SUM(pm_readings) AS matched_pm_records FROM wc;
\echo '--- B. Distinct hours in matched data'
SELECT observation_hour, COUNT(DISTINCT location_id) AS locations, SUM(pm_readings) AS pm_records FROM wc GROUP BY 1 ORDER BY 1;
\echo '--- C. Hours per location distribution'
SELECT hours_per_location, COUNT(*) AS locations FROM (SELECT location_id, COUNT(DISTINCT observation_hour) AS hours_per_location FROM wc GROUP BY 1) t GROUP BY 1 ORDER BY 1;
\echo '--- D. Unfiltered-by-weather V1 DE on 8 Dec (all records, before matching)'
SELECT DATE_TRUNC('hour', o.observed_at) hr, COUNT(DISTINCT o.location_id) locs, COUNT(*) obs, MIN(o.observed_at), MAX(o.observed_at)
FROM observations o JOIN data_sources ds ON ds.source_id=o.source_id JOIN locations l ON l.location_id=o.location_id
WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at >= :'s' AND o.observed_at < :'e' GROUP BY 1 ORDER BY 1;
\echo '--- E. PM measurements filtered (dashboard KPI) '
SELECT COUNT(*) FROM measurements m JOIN observations o ON m.observation_id=o.observation_id JOIN locations l ON o.location_id=l.location_id JOIN data_sources ds ON o.source_id=ds.source_id
WHERE m.measurement_type IN ('P1','P2') AND ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at >= :'s' AND o.observed_at < :'e' AND m.measurement_value BETWEEN 0 AND 1000;
\echo '--- F. DE V1 locations on 8 Dec regardless of PM type'
SELECT COUNT(DISTINCT o.location_id) FROM observations o JOIN data_sources ds ON ds.source_id=o.source_id JOIN locations l ON l.location_id=o.location_id
WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at >= :'s' AND o.observed_at < :'e';
