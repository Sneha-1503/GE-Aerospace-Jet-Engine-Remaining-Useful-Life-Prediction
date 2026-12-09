-- Business question: Which cycles show unusually large changes in HPC temperature or static pressure?
-- Flags use 3 times the mean absolute delta of up to 20 prior cycles.
-- A minimum of five prior differences is required. The current delta is excluded from its threshold.
-- A 1e-10 tolerance treats floating-point ties as non-spikes.
WITH differences AS (
    SELECT engine_id, time_in_cycles,
           sensor_3 - LAG(sensor_3) OVER history AS t30_raw_delta,
           sensor_11 - LAG(sensor_11) OVER history AS ps30_raw_delta,
           sensor_3_z - LAG(sensor_3_z) OVER history AS s3_delta,
           sensor_4_z - LAG(sensor_4_z) OVER history AS s4_delta,
           sensor_11_z - LAG(sensor_11_z) OVER history AS s11_delta,
           sensor_12_z - LAG(sensor_12_z) OVER history AS s12_delta
    FROM telemetry
    WINDOW history AS (PARTITION BY engine_id ORDER BY time_in_cycles)
), thresholds AS (
    SELECT *,
           AVG(ABS(s3_delta)) OVER past AS s3_past_abs_mean,
           COUNT(s3_delta) OVER past AS s3_past_n,
           AVG(ABS(s11_delta)) OVER past AS s11_past_abs_mean,
           COUNT(s11_delta) OVER past AS s11_past_n
    FROM differences
    WINDOW past AS (PARTITION BY engine_id ORDER BY time_in_cycles
                    ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING)
)
SELECT engine_id, time_in_cycles, t30_raw_delta, ps30_raw_delta,
       s3_delta, s11_delta, s3_past_abs_mean, s11_past_abs_mean,
       CASE WHEN s3_delta IS NULL OR s3_past_n < 5 THEN NULL
            WHEN ABS(s3_delta) - 3 * s3_past_abs_mean > 1e-10 THEN 1
            ELSE 0 END AS s3_spike,
       CASE WHEN s11_delta IS NULL OR s11_past_n < 5 THEN NULL
            WHEN ABS(s11_delta) - 3 * s11_past_abs_mean > 1e-10 THEN 1
            ELSE 0 END AS s11_spike
FROM thresholds
ORDER BY engine_id, time_in_cycles;
