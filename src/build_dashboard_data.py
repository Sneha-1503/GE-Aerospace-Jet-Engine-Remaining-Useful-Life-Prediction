"""Create the same reconciled snapshot for the Power BI project and its browser preview."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SENSORS = {"S4 • LPT outlet temperature": 4, "S11 • HPC static pressure": 11,
           "S12 • Fuel flow / pressure": 12}
SENSOR_SHORT = {name: name.split(" • ")[0] for name in SENSORS}


def build(root=ROOT):
    out = root / "data/dashboard"
    out.mkdir(parents=True, exist_ok=True)
    latest = pd.read_csv(root / "data/exports/rul_predictions_last_cycle.csv")
    history = pd.read_csv(root / "data/exports/rul_predictions.csv")
    telemetry = pd.read_parquet(root / "data/processed/telemetry_clean.parquet",
        columns=["subset", "split", "engine_id", "time_in_cycles", "rul_raw",
                 *[f"sensor_{n}_z_smooth" for n in SENSORS.values()]])
    fleet = latest.sort_values(["predicted_rul", "engine_id"]).reset_index(drop=True)
    fleet["priority"] = fleet.index + 1
    fleet["health_order"] = fleet.health_state_pred.map({"Critical": 1, "Warning": 2, "Healthy": 3})
    fleet["rul_bin"] = pd.cut(fleet.predicted_rul, [-1, 30, 60, 90, 120, 126], right=False,
                              labels=["0–<30", "30–<60", "60–<90", "90–<120", "120–125"]).astype(str)
    fleet["rul_bin_order"] = fleet.rul_bin.map({label: i for i, label in enumerate(
        ["0–<30", "30–<60", "60–<90", "90–<120", "120–125"], 1)})
    fleet["model_error_sq"] = (fleet.predicted_rul - fleet.true_rul_capped) ** 2
    fleet["raw_error_sq"] = (fleet.predicted_rul - fleet.true_rul) ** 2
    merged = history[["engine_id", "time_in_cycles", "predicted_rul"]].merge(
        telemetry[telemetry.split.eq("test")].drop(columns=["subset", "split", "rul_raw"]),
        on=["engine_id", "time_in_cycles"], validate="one_to_one",
    ).sort_values(["engine_id", "time_in_cycles"])
    assert len(merged) == 29_692
    trends = merged.groupby("engine_id").tail(10).groupby("engine_id")
    for n in SENSORS.values():
        source = f"sensor_{n}_z_smooth"
        direction = (trends[source].last() - trends[source].first())
        fleet[f"s{n}_trend"] = fleet.engine_id.map(direction).round(3)
    sensor_cols = [f"sensor_{n}_z_smooth" for n in SENSORS.values()]
    cohorts = telemetry.loc[telemetry.split.eq("train") & telemetry.subset.isin(fleet.subset.unique())].copy()
    cohorts["cohort"] = np.select([cohorts.rul_raw.lt(30), cohorts.rul_raw.gt(75)],
                                  ["Near failure", "Healthy"], default="Middle")
    cohorts = cohorts[cohorts.cohort.ne("Middle")].copy()
    cohorts["cycle_bin"] = cohorts.time_in_cycles.sub(1).floordiv(25).mul(25).add(1)
    # Equal weight per engine inside each 25-cycle bin, then retain counts for the pooled view.
    means = cohorts.groupby(["subset", "cohort", "cycle_bin", "engine_id"], as_index=False)[sensor_cols].mean()
    long = means.melt(["subset", "cohort", "cycle_bin", "engine_id"],
                      var_name="sensor", value_name="value")
    long["sensor"] = long.sensor.map({f"sensor_{n}_z_smooth": name for name,n in SENSORS.items()})
    group = long.groupby(["subset", "cohort", "cycle_bin", "sensor"], as_index=False).agg(
        mean_z=("value", "mean"), engines=("engine_id", "nunique"))
    group = group[group.engines.ge(5)].copy()
    importance = pd.read_csv(root / "data/exports/permutation_importance_mapped.csv")
    importance = importance.sort_values(["subset", "mean_rmse_increase"], ascending=[True, False])
    importance = importance.groupby("subset").head(12).copy()
    importance["feature_label"] = importance.feature + " · " + importance.symbol

    rows = []
    with closing(sqlite3.connect((root / "data/engine_telemetry_week3.db").resolve().as_uri()+"?mode=ro", uri=True)) as db:
        for selection in ("All", "FD001", "FD003"):
            frame = fleet if selection == "All" else fleet[fleet.subset.eq(selection)]
            for threshold in (20, 30, 40, 50):
                args = [threshold] + ([selection] if selection != "All" else [])
                sql_values = db.execute(
                    "SELECT COUNT(*), SUM(predicted_rul < ?), AVG(predicted_rul), "
                    "AVG((predicted_rul-true_rul_capped)*(predicted_rul-true_rul_capped)) "
                    ", AVG((predicted_rul-true_rul)*(predicted_rul-true_rul)) FROM fleet_latest_predictions" + (" WHERE subset=?" if selection != "All" else ""),
                    args,
                ).fetchone()
                python_values = (len(frame), int(frame.predicted_rul.lt(threshold).sum()),
                                 float(frame.predicted_rul.mean()), float(np.sqrt(frame.model_error_sq.mean())),
                                 float(np.sqrt(frame.raw_error_sq.mean())))
                sql_values = (*sql_values[:3], np.sqrt(sql_values[3]), np.sqrt(sql_values[4]))
                np.testing.assert_allclose(python_values, sql_values, atol=1e-10, rtol=1e-10)
                rows.append((selection, threshold, *python_values, *sql_values))
    reconciliation = pd.DataFrame(rows, columns=["subset","threshold","engines","flagged","mean_rul","rmse","raw_rmse",
                   "sql_engines","sql_flagged","sql_mean_rul","sql_rmse","sql_raw_rmse"])
    tables = {"fleet": fleet, "history": merged, "cohorts": group, "importance": importance}
    for name, frame in tables.items():
        frame.to_csv(out / f"{name}.csv", index=False, float_format="%.8g")
    reconciliation.to_csv(root / "docs/evidence/w4_kpi_reconciliation.csv", index=False)
    data = {name: json.loads(frame.to_json(orient="records", double_precision=7)) for name,frame in tables.items()}
    data["sensors"] = SENSORS
    (out / "dashboard_snapshot.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(reconciliation.query("threshold == 30").to_string(index=False))
    return tables, data


if __name__ == "__main__":
    build()
