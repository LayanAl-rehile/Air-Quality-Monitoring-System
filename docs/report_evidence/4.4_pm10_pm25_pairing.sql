\echo '--- PM10 vs PM2.5 recording check: V1, DE, 8 Dec 2026, values 0-1000'
CREATE TEMP TABLE f AS SELECT o.observation_id, s.sensor_type, m.measurement_type t, m.measurement_value v FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id JOIN data_sources ds ON ds.source_id=o.source_id JOIN sensors s ON s.sensor_id=o.sensor_id
 WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at>='2026-12-08' AND o.observed_at<'2026-12-09' AND m.measurement_type IN ('P1','P2') AND m.measurement_value BETWEEN 0 AND 1000;
CREATE TEMP TABLE p AS SELECT observation_id, max(sensor_type) st, max(v) FILTER (WHERE t='P1') p1, max(v) FILTER (WHERE t='P2') p2 FROM f GROUP BY 1;
SELECT (SELECT count(*) FROM f WHERE t='P1') p1_values,(SELECT count(*) FROM f WHERE t='P2') p2_values, count(*) observations,
 count(*) FILTER (WHERE p1 IS NOT NULL AND p2 IS NOT NULL) both_from_same_obs, count(*) FILTER (WHERE p1 IS NULL) only_p2, count(*) FILTER (WHERE p2 IS NULL) only_p1 FROM p;
SELECT count(*) FILTER (WHERE p1>p2) p1_greater, count(*) FILTER (WHERE p1=p2) equal, count(*) FILTER (WHERE p1<p2) p2_greater,
 round(avg(p1),2) avg_p1_paired, round(avg(p2),2) avg_p2_paired FROM p WHERE p1 IS NOT NULL AND p2 IS NOT NULL;
SELECT st sensor_type, count(*) observations, count(*) FILTER (WHERE p1<p2) p2_greater FROM p WHERE p1 IS NOT NULL AND p2 IS NOT NULL GROUP BY 1 ORDER BY 2 DESC;
\echo '--- Observations with P2 in range but P1 missing/out of range (V1, DE, 8 Dec)'
WITH a AS (SELECT o.observation_id, s.sensor_type, max(m.measurement_value) FILTER (WHERE m.measurement_type='P1') p1, max(m.measurement_value) FILTER (WHERE m.measurement_type='P2') p2
 FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id JOIN data_sources ds ON ds.source_id=o.source_id JOIN sensors s ON s.sensor_id=o.sensor_id
 WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at>='2026-12-08' AND o.observed_at<'2026-12-09' AND m.measurement_type IN ('P1','P2') GROUP BY 1,2)
SELECT sensor_type, count(*) obs, min(p1) min_p1, max(p1) max_p1, min(p2) min_p2, max(p2) max_p2, round(avg(p2),2) avg_p2
FROM a WHERE p2 BETWEEN 0 AND 1000 AND (p1 IS NULL OR p1>1000 OR p1<0) GROUP BY 1;
\echo '--- Most common P1/P2 pair among them'
WITH a AS (SELECT o.observation_id, max(m.measurement_value) FILTER (WHERE m.measurement_type='P1') p1, max(m.measurement_value) FILTER (WHERE m.measurement_type='P2') p2
 FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id JOIN data_sources ds ON ds.source_id=o.source_id
 WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at>='2026-12-08' AND o.observed_at<'2026-12-09' AND m.measurement_type IN ('P1','P2') GROUP BY 1)
SELECT p1,p2,count(*) FROM a WHERE p2 BETWEEN 0 AND 1000 AND (p1 IS NULL OR p1>1000) GROUP BY 1,2 ORDER BY 3 DESC LIMIT 5;
\echo '--- PM2.5 average excluding these 94 observations'
WITH a AS (SELECT o.observation_id, max(m.measurement_value) FILTER (WHERE m.measurement_type='P1') p1, max(m.measurement_value) FILTER (WHERE m.measurement_type='P2') p2
 FROM measurements m JOIN observations o ON o.observation_id=m.observation_id JOIN locations l ON l.location_id=o.location_id JOIN data_sources ds ON ds.source_id=o.source_id
 WHERE ds.source_name='Sensor.Community V1' AND l.country_code='DE' AND o.observed_at>='2026-12-08' AND o.observed_at<'2026-12-09' AND m.measurement_type IN ('P1','P2') GROUP BY 1)
SELECT round(avg(p2),2) avg_p2_all_in_range, round(avg(p2) FILTER (WHERE p1 BETWEEN 0 AND 1000),2) avg_p2_when_p1_valid FROM a WHERE p2 BETWEEN 0 AND 1000;
