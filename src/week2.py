"""Rebuild the C-MAPSS SQLite database and verify its causal feature export."""
import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd


SENSORS = [3, 4, 11, 12]
FLATLINE_RULE = "Week 1 flatline threshold met in every training operating condition."
FEATURE_METADATA = {"engine_id", "subset", "split", "rul", "rul_capped"}


def sql_text(root, number):
    matches = list((root / "sql").glob(f"q{number:02d}_*.sql"))
    if len(matches) != 1:
        raise ValueError(f"Expected one SQL file for query {number}")
    return matches[0].read_text(encoding="utf-8")


def connect(path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def insert_frame(connection, table, frame):
    # Table and column identifiers originate from the local, fixed schema.
    fields = ", ".join(f'"{field}"' for field in frame.columns)
    placeholders = ", ".join("?" for _ in frame.columns)
    command = f'INSERT INTO "{table}" ({fields}) VALUES ({placeholders})'
    for start in range(0, len(frame), 10_000):
        part = frame.iloc[start:start + 10_000]
        values = part.astype(object).where(part.notna(), None)
        connection.executemany(command, values.itertuples(index=False, name=None))


def build_database(root, clean):
    source = root / "data/processed"
    db_path = root / "data/engine_telemetry.db"
    temporary = db_path.with_suffix(".building")
    if temporary.exists():
        temporary.unlink()

    engine_fields = ["engine_id", "subset", "split", "unit_number"]
    engines = (clean.sort_values("time_in_cycles")
              .groupby(engine_fields, as_index=False)
              .agg(max_cycle=("time_in_cycles", "last"), true_rul_end=("rul_raw", "last")))
    engines["n_operating_conditions"] = np.where(engines.subset.isin(["FD002", "FD004"]), 6, 1)
    engines["n_fault_modes"] = np.where(engines.subset.isin(["FD003", "FD004"]), 2, 1)
    engines["true_rul_end"] = engines.true_rul_end.where(engines.split.eq("test")).astype("Int64")

    conditions = pd.read_csv(source / "operating_conditions.csv").rename(
        columns={f"op_setting_{i}": f"rounded_setting_{i}" for i in (1, 2, 3)}
    )
    selection = pd.read_csv(source / "flatline_decisions.csv")
    selection["sensor_id"] = selection.sensor.str.rsplit("_", n=1).str[-1].astype(int)
    selection["retained"] = np.where(selection.flatline, "N", "Y")
    selection["drop_reason"] = pd.Series(None, index=selection.index, dtype=object)
    selection.loc[selection.flatline, "drop_reason"] = FLATLINE_RULE
    selection = selection[["subset", "sensor_id", "retained", "drop_reason"]]

    metadata = pd.read_csv(source / "sensor_metadata.csv")
    retained_anywhere = selection.groupby("sensor_id").retained.agg(lambda values: "Y" in set(values))
    metadata["retained"] = np.where(metadata.sensor_id.map(retained_anywhere), "Y", "N")
    metadata["drop_reason"] = pd.Series(None, index=metadata.index, dtype=object)
    metadata.loc[metadata.retained.eq("N"), "drop_reason"] = FLATLINE_RULE

    fields = ["engine_id", "subset", "time_in_cycles", "op_setting_1", "op_setting_2",
              "op_setting_3", "op_condition", "rul_raw", "rul_capped_125"]
    measurements = [f"sensor_{i}" for i in range(1, 22)]
    measurements += [f"sensor_{i}_z" for i in SENSORS]
    measurements += [f"sensor_{i}_z_smooth" for i in range(1, 22)]
    telemetry = clean[fields + measurements].rename(
        columns={"rul_raw": "rul", "rul_capped_125": "rul_capped"}
    ).sort_values(["engine_id", "time_in_cycles"])

    try:
        with closing(connect(temporary)) as connection:
            connection.executescript((root / "sql/schema.sql").read_text(encoding="utf-8"))
            with connection:
                for table, frame in [("engines", engines), ("operating_conditions", conditions),
                                     ("sensor_metadata", metadata), ("sensor_selection", selection),
                                     ("telemetry", telemetry)]:
                    insert_frame(connection, table, frame)
            if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed")
            if connection.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Foreign key verification failed")
        temporary.replace(db_path)
    finally:
        temporary.unlink(missing_ok=True)
    return db_path


def reconcile_counts(clean, fleet):
    expected = (clean.groupby(["subset", "split"], as_index=False)
                .agg(pandas_engines=("engine_id", "nunique"), pandas_cycles=("engine_id", "size")))
    counts = fleet.merge(expected, on=["subset", "split"], validate="one_to_one")
    assert len(counts) == len(fleet) == len(expected) == 8
    assert counts.engines.eq(counts.pandas_engines).all()
    assert counts.cycle_rows.eq(counts.pandas_cycles).all()
    return counts[["subset", "split", "engines", "pandas_engines", "cycle_rows", "pandas_cycles"]]


def cross_check_queries(clean, health, query_results):
    labeled = clean.loc[clean.split.eq("train")]
    expected = (labeled.groupby(["subset", "health_state"], as_index=False)
                .agg(cycle_rows=("engine_id", "size"), engines=("engine_id", "nunique")))
    keys = ["subset", "health_state"]
    pd.testing.assert_frame_equal(
        health.sort_values(keys).reset_index(drop=True),
        expected[health.columns].sort_values(keys).reset_index(drop=True),
    )

    source = clean.sort_values(["engine_id", "time_in_cycles"]).set_index(["engine_id", "time_in_cycles"])
    rolling, spikes, extremes = [query_results[n].set_index(["engine_id", "time_in_cycles"])
                                 for n in (4, 5, 6)]
    basis = source.reindex(rolling.index)
    assert len(basis) == len(source) and basis.op_condition.notna().all()
    for sensor in SENSORS:
        signal = basis[f"sensor_{sensor}_z"].astype("float64")
        grouped = signal.groupby(level="engine_id", sort=False)
        mean = grouped.rolling(5, min_periods=1).mean().droplevel(0)
        np.testing.assert_allclose(rolling[f"s{sensor}_mean5"], mean, atol=1e-10, equal_nan=True)
        np.testing.assert_allclose(extremes[f"s{sensor}_run_max"], grouped.cummax(), equal_nan=True)
        np.testing.assert_allclose(extremes[f"s{sensor}_run_min"], grouped.cummin(), equal_nan=True)
        if sensor not in (3, 11):
            continue
        delta = grouped.diff()
        history = delta.abs().groupby(level="engine_id", sort=False).shift(1)
        threshold = history.groupby(level="engine_id", sort=False).rolling(20, min_periods=1)
        mean_delta = threshold.mean().droplevel(0)
        enough = threshold.count().droplevel(0).ge(5) & delta.notna()
        flags = (delta.abs() - 3 * mean_delta > 1e-10).astype(float).where(enough)
        np.testing.assert_allclose(spikes[f"s{sensor}_delta"], delta, atol=1e-10, equal_nan=True)
        np.testing.assert_allclose(spikes[f"s{sensor}_past_abs_mean"], mean_delta,
                                   atol=1e-10, equal_nan=True)
        np.testing.assert_allclose(spikes[f"s{sensor}_spike"], flags, equal_nan=True)


def add_python_features(sql_features):
    df = sql_features
    key = df.engine_id
    cycle = df.time_in_cycles.astype(float)
    added = {}
    for sensor in SENSORS:
        values = df[f"s{sensor}_z"]
        groups = values.groupby(key, sort=False)
        for window in (5, 10, 20):
            added[f"s{sensor}_std{window}"] = (groups.rolling(window, min_periods=1)
                                               .std(ddof=0).droplevel(0))
        added[f"s{sensor}_ewma10"] = (groups.ewm(span=10, adjust=False).mean().droplevel(0))
        # Ordinary least squares of signal versus cycle in the trailing 10 records.
        coordinates = pd.DataFrame({"x": cycle, "y": values, "xx": cycle.pow(2), "xy": cycle * values})
        means = (coordinates.groupby(key, sort=False).rolling(10, min_periods=2)
                 .mean().droplevel(0))
        variance = means.xx - means.x.pow(2)
        added[f"s{sensor}_slope10"] = ((means.xy - means.x * means.y) / variance.where(variance > 0))
    return pd.concat([df, pd.DataFrame(added, index=df.index)], axis=1)


def modeling_columns(frame):
    # Spike baseline helper values are auditable but deliberately omitted from inputs.
    diagnostics = {f"s{i}_past_{suffix}" for i in (3, 11) for suffix in ("n", "abs_mean")}
    return [name for name in frame.columns if name not in FEATURE_METADATA | diagnostics]


def sample_for_evidence(result):
    engines = ["FD001_train_1", "FD002_train_1", "FD003_train_1", "FD004_train_1"]
    return result.loc[result.engine_id.isin(engines)].groupby("engine_id").head(25)
