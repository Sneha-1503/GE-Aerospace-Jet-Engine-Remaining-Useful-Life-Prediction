-- Business question: What are the recent five-cycle averages of key condition-adjusted signals?
-- Four preceding records plus the current record is a five-cycle window.
SELECT engine_id, time_in_cycles,
       AVG(sensor_3) OVER five AS t30_raw_mean5,
       AVG(sensor_11) OVER five AS ps30_raw_mean5,
       AVG(sensor_3_z) OVER five AS s3_mean5,
       AVG(sensor_4_z) OVER five AS s4_mean5,
       AVG(sensor_11_z) OVER five AS s11_mean5,
       AVG(sensor_12_z) OVER five AS s12_mean5
FROM telemetry
WINDOW five AS (
    PARTITION BY engine_id ORDER BY time_in_cycles
    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
)
ORDER BY engine_id, time_in_cycles;
