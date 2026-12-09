-- One audited Week 3 estimate per engine, observed flight cycle and model version.
CREATE TABLE IF NOT EXISTS predictions (
    engine_id TEXT NOT NULL,
    time_in_cycles INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    model TEXT NOT NULL,
    predicted_rul REAL NOT NULL CHECK (predicted_rul BETWEEN 0 AND 125),
    true_rul INTEGER NOT NULL CHECK (true_rul >= 0),
    true_rul_capped INTEGER NOT NULL CHECK (true_rul_capped = MIN(true_rul, 125)),
    error REAL NOT NULL,
    error_capped REAL NOT NULL,
    health_state_pred TEXT NOT NULL CHECK (health_state_pred IN ('Critical', 'Warning', 'Healthy')),
    is_last_cycle INTEGER NOT NULL CHECK (is_last_cycle IN (0,1)),
    rul_lower REAL NOT NULL CHECK (rul_lower >= 0 AND rul_lower <= predicted_rul),
    rul_upper REAL NOT NULL CHECK (rul_upper <= 125 AND rul_upper >= predicted_rul),
    PRIMARY KEY (engine_id, time_in_cycles, model_version),
    FOREIGN KEY (engine_id, time_in_cycles) REFERENCES telemetry(engine_id, time_in_cycles)
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS predictions_fleet_queue
ON predictions (model_version, is_last_cycle, predicted_rul);

CREATE VIEW IF NOT EXISTS fleet_latest_predictions AS
SELECT e.subset, p.*
FROM predictions AS p
JOIN engines AS e USING (engine_id)
WHERE p.is_last_cycle = 1;
