-- Business question: What are each engine's highest and lowest normalized readings observed so far?
SELECT engine_id, time_in_cycles,
       MAX(sensor_3_z) OVER cumulative AS s3_run_max,
       MIN(sensor_3_z) OVER cumulative AS s3_run_min,
       MAX(sensor_4_z) OVER cumulative AS s4_run_max,
       MIN(sensor_4_z) OVER cumulative AS s4_run_min,
       MAX(sensor_11_z) OVER cumulative AS s11_run_max,
       MIN(sensor_11_z) OVER cumulative AS s11_run_min,
       MAX(sensor_12_z) OVER cumulative AS s12_run_max,
       MIN(sensor_12_z) OVER cumulative AS s12_run_min
FROM telemetry
WINDOW cumulative AS (PARTITION BY engine_id ORDER BY time_in_cycles
                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
ORDER BY engine_id, time_in_cycles;
