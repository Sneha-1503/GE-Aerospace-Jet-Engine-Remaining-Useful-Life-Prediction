-- Business question: How long do training engines last by subset?
-- Official test traces are right-truncated, so this uses observed training lifetimes only.
WITH ordered AS (
    SELECT subset, max_cycle,
           ROW_NUMBER() OVER (PARTITION BY subset ORDER BY max_cycle, engine_id) AS position,
           COUNT(*) OVER (PARTITION BY subset) AS sample_size
    FROM engines
    WHERE split = 'train'
)
SELECT subset, COUNT(*) AS engine_count, MIN(max_cycle) AS min_cycles,
       ROUND(AVG(max_cycle), 2) AS mean_cycles,
       AVG(CASE WHEN position IN ((sample_size + 1) / 2, (sample_size + 2) / 2)
                THEN max_cycle END) AS median_cycles,
       MAX(max_cycle) AS max_cycles
FROM ordered
GROUP BY subset
ORDER BY subset;
