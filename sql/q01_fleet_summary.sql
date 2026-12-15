-- Business question: How many engines and telemetry rows are available by subset and split?
WITH cycle_counts AS (
    SELECT engine_id, COUNT(*) AS cycles_recorded
    FROM telemetry
    GROUP BY engine_id
)
SELECT e.subset, e.split, COUNT(*) AS engines,
       SUM(c.cycles_recorded) AS cycle_rows,
       MAX(e.n_operating_conditions) AS operating_conditions,
       MAX(e.n_fault_modes) AS fault_modes
FROM engines AS e
JOIN cycle_counts AS c USING (engine_id)
GROUP BY e.subset, e.split
ORDER BY e.subset, CASE e.split WHEN 'train' THEN 0 ELSE 1 END;
