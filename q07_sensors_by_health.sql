-- Business question: How do condition-adjusted readings differ across training health states?
-- Calculate an engine-level mean first, then weight each engine equally within its state.
WITH labeled AS (
    SELECT t.subset, t.engine_id, t.sensor_3_z, t.sensor_4_z, t.sensor_11_z, t.sensor_12_z,
           CASE WHEN t.rul < 30 THEN 'Critical'
                WHEN t.rul <= 75 THEN 'Warning'
                ELSE 'Healthy' END AS health_state
    FROM telemetry AS t
    JOIN engines AS e USING (engine_id)
    WHERE e.split = 'train'
), engine_means AS (
    SELECT subset, engine_id, health_state, COUNT(*) AS cycles,
           AVG(sensor_3_z) AS t30, AVG(sensor_4_z) AS t50,
           AVG(sensor_11_z) AS ps30, AVG(sensor_12_z) AS phi
    FROM labeled
    GROUP BY subset, engine_id, health_state
)
SELECT subset, health_state, COUNT(*) AS engines, SUM(cycles) AS cycle_rows,
       AVG(t30) AS mean_t30_z, AVG(t50) AS mean_t50_z,
       AVG(ps30) AS mean_ps30_z, AVG(phi) AS mean_phi_z
FROM engine_means
GROUP BY subset, health_state
ORDER BY subset, CASE health_state WHEN 'Critical' THEN 0 WHEN 'Warning' THEN 1 ELSE 2 END;
