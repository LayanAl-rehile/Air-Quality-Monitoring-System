\echo '--- 1. PM outside review range (DE), by type'
SELECT m.measurement_type, COUNT(*) total, COUNT(*) FILTER (WHERE m.measurement_value<0) neg, COUNT(*) FILTER (WHERE m.measurement_value>1000) gt1000,
 COUNT(*) FILTER (WHERE m.measurement_value=1999.90) v1999_9, COUNT(DISTINCT o.sensor_id) FILTER (WHERE m.measurement_value>1000) sensors_gt1000
FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id
WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND (m.measurement_value<0 OR m.measurement_value>1000) GROUP BY 1;
\echo '--- 1b. distinct sensors / top values >1000'
SELECT m.measurement_value, COUNT(*), COUNT(DISTINCT o.sensor_id) FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id
WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND m.measurement_value>1000 GROUP BY 1 ORDER BY 2 DESC LIMIT 5;
\echo '--- 1c. sensor types of >1000'
SELECT st.*, COUNT(*) FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id JOIN sensors s ON s.sensor_id=o.sensor_id
CROSS JOIN LATERAL (SELECT s.sensor_type) st
WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND m.measurement_value>1000 GROUP BY 1 ORDER BY 2 DESC LIMIT 5;
\echo '--- 1d. all PM measurements DE'
SELECT COUNT(*) FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2');
\echo '--- 1e. zero PM DE'
SELECT COUNT(*) FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id WHERE l.country_code='DE' AND m.measurement_type IN ('P1','P2') AND m.measurement_value=0;
\echo '--- 2. cross-source overlap groups'
SELECT COUNT(*) FROM (SELECT o.external_record_id, s.external_sensor_id, o.observed_at FROM observations o JOIN sensors s ON s.sensor_id=o.sensor_id GROUP BY 1,2,3 HAVING COUNT(DISTINCT o.source_id)>1) x;
\echo '--- 2b. obs by source'
SELECT ds.source_name, COUNT(*) FROM observations o JOIN data_sources ds ON ds.source_id=o.source_id GROUP BY 1;
\echo '--- 3. sampling rate null'
SELECT COUNT(*) total, COUNT(*) FILTER (WHERE sampling_rate IS NULL) null_sr FROM observations;
