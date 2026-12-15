PRAGMA foreign_keys = ON;

CREATE TABLE engines (
    engine_id TEXT PRIMARY KEY NOT NULL,
    subset TEXT NOT NULL CHECK (subset IN ('FD001', 'FD002', 'FD003', 'FD004')),
    split TEXT NOT NULL CHECK (split IN ('train', 'test')),
    unit_number INTEGER NOT NULL CHECK (unit_number > 0),
    n_operating_conditions INTEGER NOT NULL
        CHECK (n_operating_conditions = CASE WHEN subset IN ('FD002', 'FD004') THEN 6 ELSE 1 END),
    n_fault_modes INTEGER NOT NULL
        CHECK (n_fault_modes = CASE WHEN subset IN ('FD001', 'FD002') THEN 1 ELSE 2 END),
    max_cycle INTEGER NOT NULL CHECK (max_cycle > 0),
    true_rul_end INTEGER,
    UNIQUE (subset, split, unit_number),
    UNIQUE (engine_id, subset),
    CHECK ((split = 'train' AND true_rul_end IS NULL) OR
           (split = 'test' AND true_rul_end IS NOT NULL AND true_rul_end >= 0))
) WITHOUT ROWID;

CREATE TABLE operating_conditions (
    subset TEXT NOT NULL CHECK (subset IN ('FD001', 'FD002', 'FD003', 'FD004')),
    op_condition INTEGER NOT NULL CHECK (op_condition BETWEEN 1 AND
        CASE WHEN subset IN ('FD002', 'FD004') THEN 6 ELSE 1 END),
    rounded_setting_1 REAL NOT NULL,
    rounded_setting_2 REAL NOT NULL,
    rounded_setting_3 REAL NOT NULL,
    PRIMARY KEY (subset, op_condition),
    UNIQUE (subset, rounded_setting_1, rounded_setting_2, rounded_setting_3)
) WITHOUT ROWID;

CREATE TABLE sensor_metadata (
    sensor_id INTEGER PRIMARY KEY CHECK (sensor_id BETWEEN 1 AND 21),
    symbol TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    unit TEXT NOT NULL,
    component TEXT NOT NULL,
    retained TEXT NOT NULL CHECK (retained IN ('Y','N')),
    drop_reason TEXT,
    CHECK ((retained = 'Y' AND drop_reason IS NULL) OR
           (retained = 'N' AND drop_reason IS NOT NULL))
);

CREATE TABLE sensor_selection (
    subset TEXT NOT NULL CHECK (subset IN ('FD001', 'FD002', 'FD003', 'FD004')),
    sensor_id INTEGER NOT NULL REFERENCES sensor_metadata(sensor_id),
    retained TEXT NOT NULL CHECK (retained IN ('Y','N')),
    drop_reason TEXT,
    PRIMARY KEY (subset, sensor_id),
    CHECK ((retained = 'Y' AND drop_reason IS NULL) OR
           (retained = 'N' AND drop_reason IS NOT NULL))
) WITHOUT ROWID;

CREATE TABLE telemetry (
    engine_id TEXT NOT NULL,
    subset TEXT NOT NULL,
    time_in_cycles INTEGER NOT NULL CHECK (time_in_cycles > 0),
    op_setting_1 REAL NOT NULL,
    op_setting_2 REAL NOT NULL,
    op_setting_3 REAL NOT NULL,
    op_condition INTEGER NOT NULL,
    rul INTEGER NOT NULL CHECK (rul >= 0),
    rul_capped INTEGER NOT NULL CHECK (rul_capped = MIN(rul, 125)),
    sensor_1 REAL, sensor_2 REAL, sensor_3 REAL, sensor_4 REAL,
    sensor_5 REAL, sensor_6 REAL, sensor_7 REAL, sensor_8 REAL,
    sensor_9 REAL, sensor_10 REAL, sensor_11 REAL, sensor_12 REAL,
    sensor_13 REAL, sensor_14 REAL, sensor_15 REAL, sensor_16 REAL,
    sensor_17 REAL, sensor_18 REAL, sensor_19 REAL, sensor_20 REAL, sensor_21 REAL,
    sensor_3_z REAL, sensor_4_z REAL, sensor_11_z REAL, sensor_12_z REAL,
    sensor_1_z_smooth REAL, sensor_2_z_smooth REAL, sensor_3_z_smooth REAL,
    sensor_4_z_smooth REAL, sensor_5_z_smooth REAL, sensor_6_z_smooth REAL,
    sensor_7_z_smooth REAL, sensor_8_z_smooth REAL, sensor_9_z_smooth REAL,
    sensor_10_z_smooth REAL, sensor_11_z_smooth REAL, sensor_12_z_smooth REAL,
    sensor_13_z_smooth REAL, sensor_14_z_smooth REAL, sensor_15_z_smooth REAL,
    sensor_16_z_smooth REAL, sensor_17_z_smooth REAL, sensor_18_z_smooth REAL,
    sensor_19_z_smooth REAL, sensor_20_z_smooth REAL, sensor_21_z_smooth REAL,
    PRIMARY KEY (engine_id, time_in_cycles),
    FOREIGN KEY (engine_id, subset) REFERENCES engines(engine_id, subset),
    FOREIGN KEY (subset, op_condition) REFERENCES operating_conditions(subset, op_condition)
) WITHOUT ROWID;

-- The WITHOUT ROWID primary key is the engine/cycle index used by the windows.
CREATE INDEX telemetry_by_condition ON telemetry (subset, op_condition);
