-- Business question: How many training cycles and distinct engines appear in each health state?
-- One engine can contribute to several states. These hindsight labels are excluded from features.
WITH labeled AS (
    SELECT t.subset, t.engine_id,
           CASE WHEN t.rul < 30 THEN 'Critical'
                WHEN t.rul <= 75 THEN 'Warning'
                ELSE 'Healthy' END AS health_state
    FROM telemetry AS t
    JOIN engines AS e USING (engine_id)
    WHERE e.split = 'train'
)
SELECT subset, health_state, COUNT(*) AS cycle_rows, COUNT(DISTINCT engine_id) AS engines
FROM labeled
GROUP BY subset, health_state
ORDER BY subset, CASE health_state WHEN 'Critical' THEN 0 WHEN 'Warning' THEN 1 ELSE 2 END;
