"""Train per-subset RUL models from Week 2 features with engine-disjoint splits."""
import argparse
from ast import literal_eval
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from joblib import dump, load, parallel_backend
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, RandomizedSearchCV, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

SEED = 42
CAP = 125
SUBSETS = ("FD001", "FD003")
SENSORS = (2, 3, 4, 7, 8, 9, 11, 12, 13, 14, 15, 17, 20, 21)
KEY_SENSORS = (3, 4, 11, 12)
KEYS = ["engine_id", "subset", "split", "time_in_cycles"]
CAPPED = ("Ridge", "Random Forest", "HistGradientBoosting")
RAW_MODEL = "HistGradientBoosting (raw target)"
MODEL_VERSION = "week3-v1"
SCALABLE = ("mean20", "std10", "slope10", "ewma10")


def import_week2(csv_file, out):
    """Read a focused extract of the Week 2 export and verify its complete-file checksum."""
    with csv_file.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    expected = (out.parent / "model_features.sha256").read_text(encoding="utf-8").split()[0]
    if checksum != expected:
        raise ValueError("The Week 2 feature export checksum differs from the verified source.")
    columns = KEYS + [f"sensor_{i}_z_smooth" for i in SENSORS]
    columns += [f"s{i}_{item}" for i in KEY_SENSORS for item in SCALABLE]
    # Leave Week 2 RUL labels out of the design matrix. Official labels are opened after selection.
    blocks = []
    for block in pd.read_csv(csv_file, usecols=columns, chunksize=30_000):
        blocks.append(block.loc[block.subset.isin(SUBSETS), columns])
    subset_data = pd.concat(blocks, ignore_index=True).sort_values(["engine_id", "time_in_cycles"])
    assert not subset_data.duplicated(["engine_id", "time_in_cycles"]).any()
    assert len(subset_data) == 75_043
    subset_data.to_parquet(out, index=False, compression="zstd")


def prepare_features(rows, subset, condition_statistics):
    """Recover sensor-unit features, then derive offsets from past observations."""
    stats = condition_statistics.loc[condition_statistics.subset.eq(subset)].set_index("sensor")
    out = pd.DataFrame({"flight_cycle": rows.time_in_cycles.astype(float)}, index=rows.index)
    for i in SENSORS:
        mean, std = stats.loc[f"sensor_{i}", ["mean", "std"]].astype(float)
        assert std > 0
        raw = rows[f"sensor_{i}_z_smooth"].mul(std).add(mean)
        group = rows.engine_id
        past_first10 = (raw.where(rows.time_in_cycles.le(10)).groupby(group).expanding()
                        .mean().droplevel(0).reindex(rows.index))
        out[f"s{i}_smooth10"] = raw
        out[f"s{i}_offset_first10"] = raw - past_first10
        out[f"s{i}_offset_15"] = raw - raw.groupby(group).shift(15).fillna(past_first10)
    for i in KEY_SENSORS:
        mean, std = stats.loc[f"sensor_{i}", ["mean", "std"]].astype(float)
        for item in SCALABLE:
            values = rows[f"s{i}_{item}"].mul(std)
            if item == "mean20" or item == "ewma10":
                values = values + mean
            if item == "slope10":
                assert values.isna().eq(rows.time_in_cycles.eq(1)).all()
                values = values.fillna(0)
            out[f"s{i}_{item}"] = values
    assert np.isfinite(out.to_numpy()).all()
    return out


def bounded(prediction, capped):
    return np.clip(prediction, 0, CAP if capped else None)


def metric_values(actual, prediction, capped=True):
    actual = np.asarray(actual, dtype=float)
    if capped:
        actual = actual.clip(max=CAP)
    prediction = bounded(prediction, capped)
    error = prediction - actual
    penalty = np.expm1(np.where(error < 0, -error / 13, error / 10))
    return {
        "rmse": float(mean_squared_error(actual, prediction) ** 0.5),
        "mae": float(mean_absolute_error(actual, prediction)),
        "r2": float(r2_score(actual, prediction)),
        "nasa_score": float(penalty.sum()),
        "over_by_gt20_pct": float(100 * np.mean(error > 20)),
        "bias": float(np.mean(error)),
        "n": len(actual),
    }


def cv_scorer(estimator, features, actual):
    values = metric_values(actual, estimator.predict(features), capped=True)
    return {
        "neg_rmse": -values["rmse"], "neg_mae": -values["mae"], "r2": values["r2"],
        "neg_nasa_score": -values["nasa_score"], "neg_over_by_gt20_pct": -values["over_by_gt20_pct"],
    }


def parameter_space(name):
    if name == "Random Forest":
        return {
            "randomforestregressor__n_estimators": [20, 28, 36],
            "randomforestregressor__max_depth": [8, 10, 12, 15],
            "randomforestregressor__min_samples_leaf": [5, 9, 15, 25],
            "randomforestregressor__max_features": [.16, .24, .34, .48],
            "randomforestregressor__max_samples": [.30, .42, .55],
        }
    return {
        "histgradientboostingregressor__max_iter": [100, 150, 210, 275],
        "histgradientboostingregressor__learning_rate": [.035, .055, .075, .105],
        "histgradientboostingregressor__max_leaf_nodes": [11, 17, 25, 35],
        "histgradientboostingregressor__min_samples_leaf": [15, 25, 40, 65],
        "histgradientboostingregressor__l2_regularization": [0.0, .25, 1.0, 4.0],
        "histgradientboostingregressor__max_features": [.40, .65, .85, 1.0],
    }


def fresh_candidates():
    return {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=10)),
        "Random Forest": make_pipeline(RandomForestRegressor(random_state=SEED, n_jobs=1)),
        "HistGradientBoosting": make_pipeline(
            HistGradientBoostingRegressor(random_state=SEED, early_stopping=False)),
    }


def validation_endpoints(rows):
    # Five pseudo-last-cycles per held-out engine at prespecified fractions of its lifetime.
    fractions = np.array([.25, .425, .60, .775, .95])
    by_engine = rows.groupby("engine_id", sort=False)
    return np.concatenate([
        group.index.to_numpy()[np.ceil(fractions * len(group)).astype(int) - 1]
        for _, group in by_engine
    ])


def split_design(train_rows):
    raw = train_rows.groupby("engine_id").time_in_cycles.transform("max") - train_rows.time_in_cycles
    splitter = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=SEED)
    dev_pos, held_pos = next(splitter.split(train_rows, groups=train_rows.engine_id))
    dev, held = train_rows.iloc[dev_pos], train_rows.iloc[held_pos]
    fit_ids, held_ids = set(dev.engine_id), set(held.engine_id)
    assert fit_ids.isdisjoint(held_ids) and len(fit_ids) == 80 and len(held_ids) == 20
    grouped = GroupKFold(n_splits=5)
    audit = [{"split": "development vs held out", "fit_engines": len(fit_ids),
              "eval_engines": len(held_ids), "overlap": len(fit_ids & held_ids)}]
    for fold, (fit, evaluate) in enumerate(grouped.split(dev, groups=dev.engine_id), 1):
        left, right = set(dev.engine_id.iloc[fit]), set(dev.engine_id.iloc[evaluate])
        assert left.isdisjoint(right)
        audit.append({"split": f"development CV fold {fold}", "fit_engines": len(left),
                      "eval_engines": len(right), "overlap": len(left & right)})
    membership = pd.DataFrame([
        (engine, "development" if engine in fit_ids else "held_out_engine")
        for engine in sorted(fit_ids | held_ids)
    ], columns=["engine_id", "development_split"])
    return raw, dev, held, grouped, audit, membership


def fit_subset(root, subset, rows, stats, jobs, reuse_search=False):
    training = rows.loc[rows.split.eq("train")]
    raw, dev, held, grouped, audits, membership = split_design(training)
    membership.to_csv(root / f"data/exports/split_membership_{subset}.csv", index=False)
    train_x = prepare_features(training, subset, stats)
    # Verify feature values at an early prefix are unchanged when subsequent rows are removed.
    prefix = training.loc[training.engine_id.eq(training.engine_id.iloc[0])].head(9)
    pd.testing.assert_frame_equal(prepare_features(prefix, subset, stats), train_x.loc[prefix.index])
    dev_x, dev_y = train_x.loc[dev.index], raw.loc[dev.index]
    endpoints = validation_endpoints(held)
    held_x, held_y = train_x.loc[endpoints], raw.loc[endpoints]

    tuned, metrics, validation_predictions, params = {}, [], [], {}
    candidates = fresh_candidates()
    with parallel_backend("threading"), threadpool_limits(limits=1):
        for name in (*CAPPED, RAW_MODEL):
            print(f"{subset} · fitting {name}", flush=True)
            if name in ("Random Forest", "HistGradientBoosting"):
                search_path = root / f"data/exports/search_{subset}_{name.replace(' ', '_')}.csv"
                if reuse_search and search_path.is_file():
                    result = pd.read_csv(search_path)
                    assert len(result) == 25 and result.mean_test_neg_rmse.notna().all()
                    best_row = result.loc[result.mean_test_neg_rmse.idxmax()]
                    best_params = literal_eval(best_row.params)
                    best = clone(candidates[name]).set_params(**best_params)
                else:
                    search = RandomizedSearchCV(
                        candidates[name], parameter_space(name), n_iter=25, scoring=cv_scorer,
                        refit="neg_rmse", cv=grouped, n_jobs=jobs, random_state=SEED,
                        error_score="raise", return_train_score=False,
                    )
                    search.fit(dev_x, dev_y.clip(upper=CAP), groups=dev.engine_id)
                    result = pd.DataFrame(search.cv_results_)
                    result.to_csv(search_path, index=False)
                    best, best_row = clone(search.best_estimator_), result.iloc[search.best_index_]
                    best_params = search.best_params_
                cv = {
                    score: float(best_row[f"mean_test_{score}"])
                    for score in ("neg_rmse", "neg_mae", "r2", "neg_nasa_score", "neg_over_by_gt20_pct")
                }
                params[name] = best_params
            else:
                best = clone(candidates["Ridge"] if name == "Ridge" else tuned["HistGradientBoosting"])
                target = dev_y if name == RAW_MODEL else dev_y.clip(upper=CAP)
                result = cross_validate(best, dev_x, target, groups=dev.engine_id,
                                        cv=grouped, scoring=cv_scorer, n_jobs=jobs, error_score="raise")
                cv = {key.removeprefix("test_"): float(np.mean(value))
                      for key, value in result.items() if key.startswith("test_")}
                params[name] = (params["HistGradientBoosting"].copy() if name == RAW_MODEL else {"ridge__alpha": 10})
            tuned[name] = best
            tuned_target = dev_y if name == RAW_MODEL else dev_y.clip(upper=CAP)
            evaluated = clone(best).fit(dev_x, tuned_target)
            val_pred = evaluated.predict(held_x)
            metrics.append({
                "subset": subset, "model": name, "evaluation": "GroupKFold mean",
                "reference": "capped", "rmse": -cv["neg_rmse"], "mae": -cv["neg_mae"],
                "r2": cv["r2"], "nasa_score": -cv["neg_nasa_score"],
                "over_by_gt20_pct": -cv["neg_over_by_gt20_pct"], "bias": None, "n": len(dev),
            })
            metrics.append({
                "subset": subset, "model": name, "evaluation": "held-out engine endpoints",
                "reference": "capped", **metric_values(held_y, val_pred),
            })
            validation_predictions.append(pd.DataFrame({
                "subset": subset, "model": name, "engine_id": training.loc[endpoints, "engine_id"].to_numpy(),
                "time_in_cycles": training.loc[endpoints, "time_in_cycles"].to_numpy(),
                "actual_rul_capped": held_y.clip(upper=CAP).to_numpy(), "pred_rul_capped": bounded(val_pred, True),
            }))
            print(f"{subset} · {name} held-out endpoint RMSE {metrics[-1]['rmse']:.2f}", flush=True)

        ranked = sorted((m for m in metrics if m["model"] in CAPPED
                         and m["evaluation"] == "held-out engine endpoints"),
                        key=lambda m: (m["rmse"], m["nasa_score"], m["model"]))
        champion = ranked[0]["model"]
        chosen_dev = clone(tuned[champion]).fit(dev_x, dev_y.clip(upper=CAP))
        importance = permutation_importance(
            chosen_dev, held_x, held_y.clip(upper=CAP), n_repeats=12, random_state=SEED,
            scoring="neg_root_mean_squared_error", n_jobs=jobs,
        )
        importance_table = pd.DataFrame({
            "subset": subset, "feature": held_x.columns,
            "mean_rmse_increase": importance.importances_mean,
            "std_rmse_increase": importance.importances_std,
        }).sort_values("mean_rmse_increase", ascending=False)

        # Architecture choice is fixed before official test labels are opened.
        final = {name: clone(estimator).fit(train_x, raw if name == RAW_MODEL else raw.clip(upper=CAP))
                 for name, estimator in tuned.items()}
    validations = pd.concat(validation_predictions, ignore_index=True)
    residuals = validations.query("model == @champion")
    margin = float(np.quantile(np.abs(residuals.pred_rul_capped - residuals.actual_rul_capped), .90))
    for entry in audits:
        entry["subset"] = subset
    print(f"{subset} · pre-test champion: {champion}", flush=True)
    return {"champion": champion, "estimators": final, "params": params, "error_band": margin,
            "feature_names": train_x.columns.tolist(), "metrics": metrics, "validation": validations,
            "audit": audits, "importance": importance_table}


def evaluate_subset(subset, result, all_rows, stats, truth):
    test = all_rows.loc[all_rows.split.eq("test")].copy()
    assert len(truth) == test.engine_id.nunique() == 100
    x = prepare_features(test, subset, stats)
    test["last_cycle"] = test.groupby("engine_id").time_in_cycles.transform("max")
    test["unit_number"] = test.engine_id.str.rsplit("_", n=1).str[-1].astype(int)
    assert set(test.unit_number) == set(truth.index)
    test["true_rul"] = test.last_cycle - test.time_in_cycles + test.unit_number.map(truth)
    test["true_rul_capped"] = test.true_rul.clip(upper=CAP)
    test["is_last_cycle"] = test.time_in_cycles.eq(test.last_cycle)
    last = test.is_last_cycle
    latest = []
    for name, model in result["estimators"].items():
        pred = model.predict(x)
        for reference in ("capped", "raw"):
            values = metric_values(test.loc[last, "true_rul"], pred[last.to_numpy()], reference == "capped")
            result["metrics"].append({
                "subset": subset, "model": name, "evaluation": "official test endpoints",
                "reference": reference, **values,
            })
        latest.append(pd.DataFrame({
            "subset": subset, "model": name, "engine_id": test.loc[last, "engine_id"].to_numpy(),
            "last_cycle": test.loc[last, "last_cycle"].to_numpy(),
            "true_rul": test.loc[last, "true_rul"].to_numpy(),
            "true_rul_capped": test.loc[last, "true_rul_capped"].to_numpy(),
            "prediction_on_capped_scale": bounded(pred[last.to_numpy()], True),
            "prediction_no_upper_clip": bounded(pred[last.to_numpy()], False),
        }))
        if name == result["champion"]:
            test["predicted_rul"] = bounded(pred, True)
    test["error"] = test.predicted_rul - test.true_rul
    test["error_capped"] = test.predicted_rul - test.true_rul_capped
    test["health_state_pred"] = np.select(
        [test.predicted_rul.lt(30), test.predicted_rul.le(75)], ["Critical", "Warning"], default="Healthy",
    )
    test["model"] = result["champion"]
    test["model_version"] = MODEL_VERSION
    test["error_band"] = result["error_band"]
    test["rul_lower"] = (test.predicted_rul - test.error_band).clip(lower=0)
    test["rul_upper"] = (test.predicted_rul + test.error_band).clip(upper=CAP)
    prediction_columns = ["subset", "engine_id", "time_in_cycles", "last_cycle", "is_last_cycle",
                          "predicted_rul", "true_rul", "true_rul_capped", "error", "error_capped",
                          "health_state_pred", "model", "model_version", "error_band", "rul_lower", "rul_upper"]
    return test[prediction_columns], pd.concat(latest, ignore_index=True), x


def train(root, jobs, reuse_search=False):
    features = pd.read_parquet(root / "data/input/week2_features_FD001_FD003.parquet")
    stats = pd.read_csv(root / "data/input/condition_sensor_statistics.csv")
    exports = root / "data/exports"
    archive = root / "data/input/CMAPSSData.zip"
    results = {subset: fit_subset(root, subset, features.loc[features.subset.eq(subset)], stats, jobs, reuse_search)
               for subset in SUBSETS}
    forecasts, comparisons, audit, importance, validation, metrics = [], [], [], [], [], []
    bundles = {}
    with ZipFile(archive) as zipped:
        for subset, result in results.items():
            labels = pd.read_csv(zipped.open(f"RUL_{subset}.txt"), sep=r"\s+", header=None)[0]
            truth = labels.set_axis(range(1, len(labels) + 1))
            prediction, comparison, test_x = evaluate_subset(
                subset, result, features.loc[features.subset.eq(subset)], stats, truth,
            )
            forecasts.append(prediction)
            comparisons.append(comparison)
            validation.append(result["validation"])
            audit.extend(result["audit"])
            metrics.extend(result["metrics"])
            importance.append(result["importance"])
            model = result["estimators"][result["champion"]]
            bundle = {"model": model, "candidate_models": result["estimators"],
                      "feature_names": result["feature_names"], "champion": result["champion"],
                      "params": result["params"], "error_band": result["error_band"]}
            bundles[subset] = bundle
            path = root / f"models/rul_model_{subset}.joblib"
            dump({"subset": subset, "version": MODEL_VERSION, **bundle}, path, compress=3)
            restored = bounded(load(path)["model"].predict(test_x.head(10)), True)
            np.testing.assert_allclose(restored, prediction.predicted_rul.head(10))
    model_pack = {"version": MODEL_VERSION, "rul_cap": CAP, "models": bundles}
    dump(model_pack, root / "models/rul_model.joblib", compress=3)
    predictions = pd.concat(forecasts, ignore_index=True)
    assert not predictions.duplicated(["engine_id", "time_in_cycles"]).any()
    predictions.to_csv(exports / "rul_predictions.csv", index=False, float_format="%.8g")
    final = predictions.loc[predictions.is_last_cycle].sort_values(["subset", "predicted_rul", "engine_id"])
    assert len(final) == final.engine_id.nunique() == 200
    final.to_csv(exports / "rul_predictions_last_cycle.csv", index=False, float_format="%.8g")
    pd.concat(comparisons).to_csv(exports / "all_candidate_test_endpoints.csv", index=False, float_format="%.8g")
    pd.concat(validation).to_csv(exports / "held_out_predictions.csv", index=False, float_format="%.8g")
    pd.DataFrame(audit).to_csv(exports / "split_audit.csv", index=False)
    pd.DataFrame(metrics).to_csv(exports / "model_comparison.csv", index=False, float_format="%.8g")
    pd.concat(importance).to_csv(exports / "permutation_importance.csv", index=False, float_format="%.8g")
    (exports / "champions.json").write_text(
        json.dumps({s: {"model": r["champion"], "params": r["params"][r["champion"]],
                        "error_band": r["error_band"]} for s, r in results.items()}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(pd.DataFrame(metrics).to_string(index=False), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--week2-csv", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--reuse-search", action="store_true",
                        help="Resume from completed searches for this unchanged input and split.")
    options = parser.parse_args()
    if options.week2_csv:
        import_week2(options.week2_csv, options.root / "data/input/week2_features_FD001_FD003.parquet")
    train(options.root, options.jobs, options.reuse_search)


if __name__ == "__main__":
    main()
