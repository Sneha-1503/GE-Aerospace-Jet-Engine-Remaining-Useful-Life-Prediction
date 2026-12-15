-- Business question: Which causal sensor features can be supplied to the RUL models by engine and cycle?
-- RUL labels, split, subset and engine ID remain separate from the model input allowlist.
WITH history_features AS (
    SELECT engine_id, time_in_cycles, op_condition,
           sensor_2_z_smooth, sensor_3_z_smooth, sensor_4_z_smooth, sensor_6_z_smooth, sensor_7_z_smooth, sensor_8_z_smooth,
           sensor_9_z_smooth, sensor_10_z_smooth, sensor_11_z_smooth, sensor_12_z_smooth, sensor_13_z_smooth, sensor_14_z_smooth,
           sensor_15_z_smooth, sensor_16_z_smooth, sensor_17_z_smooth, sensor_20_z_smooth, sensor_21_z_smooth,
           sensor_3_z AS s3_z, sensor_4_z AS s4_z, sensor_11_z AS s11_z, sensor_12_z AS s12_z,
           AVG(sensor_3_z) OVER five AS s3_mean5,
           AVG(sensor_3_z) OVER ten AS s3_mean10,
           AVG(sensor_3_z) OVER twenty AS s3_mean20,
           AVG(sensor_4_z) OVER five AS s4_mean5,
           AVG(sensor_4_z) OVER ten AS s4_mean10,
           AVG(sensor_4_z) OVER twenty AS s4_mean20,
           AVG(sensor_11_z) OVER five AS s11_mean5,
           AVG(sensor_11_z) OVER ten AS s11_mean10,
           AVG(sensor_11_z) OVER twenty AS s11_mean20,
           AVG(sensor_12_z) OVER five AS s12_mean5,
           AVG(sensor_12_z) OVER ten AS s12_mean10,
           AVG(sensor_12_z) OVER twenty AS s12_mean20,
           sensor_3_z - LAG(sensor_3_z) OVER cumulative AS s3_delta,
           sensor_4_z - LAG(sensor_4_z) OVER cumulative AS s4_delta,
           sensor_11_z - LAG(sensor_11_z) OVER cumulative AS s11_delta,
           sensor_12_z - LAG(sensor_12_z) OVER cumulative AS s12_delta,
           MAX(sensor_3_z) OVER cumulative AS s3_run_max,
           MIN(sensor_3_z) OVER cumulative AS s3_run_min,
           MAX(sensor_4_z) OVER cumulative AS s4_run_max,
           MIN(sensor_4_z) OVER cumulative AS s4_run_min,
           MAX(sensor_11_z) OVER cumulative AS s11_run_max,
           MIN(sensor_11_z) OVER cumulative AS s11_run_min,
           MAX(sensor_12_z) OVER cumulative AS s12_run_max,
           MIN(sensor_12_z) OVER cumulative AS s12_run_min,
           (sensor_3_z - FIRST_VALUE(sensor_3_z) OVER cumulative)
               / MAX(time_in_cycles - 1, 1) AS s3_drift_per_cycle,
           (sensor_4_z - FIRST_VALUE(sensor_4_z) OVER cumulative)
               / MAX(time_in_cycles - 1, 1) AS s4_drift_per_cycle,
           (sensor_11_z - FIRST_VALUE(sensor_11_z) OVER cumulative)
               / MAX(time_in_cycles - 1, 1) AS s11_drift_per_cycle,
           (sensor_12_z - FIRST_VALUE(sensor_12_z) OVER cumulative)
               / MAX(time_in_cycles - 1, 1) AS s12_drift_per_cycle
    FROM telemetry
    WINDOW cumulative AS (PARTITION BY engine_id ORDER BY time_in_cycles
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
           five AS (PARTITION BY engine_id ORDER BY time_in_cycles ROWS BETWEEN 4 PRECEDING AND CURRENT ROW),
           ten AS (PARTITION BY engine_id ORDER BY time_in_cycles ROWS BETWEEN 9 PRECEDING AND CURRENT ROW),
           twenty AS (PARTITION BY engine_id ORDER BY time_in_cycles ROWS BETWEEN 19 PRECEDING AND CURRENT ROW)
), thresholds AS (
    SELECT *,
           AVG(ABS(s3_delta)) OVER past AS s3_past_abs_mean,
           COUNT(s3_delta) OVER past AS s3_past_n,
           AVG(ABS(s11_delta)) OVER past AS s11_past_abs_mean,
           COUNT(s11_delta) OVER past AS s11_past_n
    FROM history_features
    WINDOW past AS (PARTITION BY engine_id ORDER BY time_in_cycles
                    ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING)
), labels AS (
    SELECT t.engine_id, t.time_in_cycles, t.subset, e.split, t.rul, t.rul_capped
    FROM telemetry AS t
    JOIN engines AS e USING (engine_id)
)
SELECT f.*, l.subset, l.split, l.rul, l.rul_capped,
       CASE WHEN s3_delta IS NULL OR s3_past_n < 5 THEN NULL
            WHEN ABS(s3_delta) - 3 * s3_past_abs_mean > 1e-10 THEN 1
            ELSE 0 END AS s3_spike,
       CASE WHEN s11_delta IS NULL OR s11_past_n < 5 THEN NULL
            WHEN ABS(s11_delta) - 3 * s11_past_abs_mean > 1e-10 THEN 1
            ELSE 0 END AS s11_spike
FROM thresholds AS f
JOIN labels AS l USING (engine_id, time_in_cycles)
ORDER BY f.engine_id, f.time_in_cycles;
