"""Create Week 3 review charts, benchmark documentation and SQLite predictions."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SUBSETS = ("FD001", "FD003")
WINDOWS = ("<30", "30–75", "76–125")
ALGORITHMS = ("Ridge", "Random Forest", "HistGradientBoosting", "HistGradientBoosting (raw target)")


def table_figure(frame, title, note, filepath, widths=None):
    fig, ax = plt.subplots(figsize=(12, max(3, .36 * len(frame) + 1.3)), layout="constrained")
    ax.axis("off")
    ax.set_title(title, loc="left", fontsize=16, fontweight="bold", color="#1d4658")
    table = ax.table(cellText=frame.values, colLabels=frame.columns, cellLoc="center",
                     colWidths=widths, bbox=[0, .10, 1, .82])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    for (row, _), cell in table.get_celld().items():
        color = "#214f65" if row == 0 else "#edf5f8" if row % 2 else "white"
        cell.set_facecolor(color)
        cell.set_edgecolor("#d5e1e6")
        if row == 0:
            cell.set_text_props(color="white", weight="bold")
    ax.text(0, .025, note, fontsize=9, color="#395a68")
    fig.savefig(filepath, dpi=150)
    plt.close(fig)


def import_predictions(root, source_db, predictions):
    target = root / "data/engine_telemetry_week3.db"
    temporary = target.with_suffix(".building")
    fields = [
        "engine_id", "time_in_cycles", "model_version", "model", "predicted_rul",
        "true_rul", "true_rul_capped", "error", "error_capped", "health_state_pred",
        "is_last_cycle", "rul_lower", "rul_upper",
    ]
    try:
        with closing(sqlite3.connect(source_db.resolve().as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(temporary)) as connection:
                source.backup(connection)
                connection.execute("PRAGMA foreign_keys = ON")
                connection.executescript((root / "sql/predictions.sql").read_text(encoding="utf-8"))
                with connection:
                    connection.execute("DELETE FROM predictions WHERE model_version = ?",
                                       (predictions.model_version.iloc[0],))
                    insert = (f"INSERT INTO predictions ({', '.join(fields)}) "
                              f"VALUES ({', '.join('?' for _ in fields)})")
                    connection.executemany(insert, predictions[fields].itertuples(index=False, name=None))
                counts = connection.execute("SELECT COUNT(*), SUM(is_last_cycle) FROM predictions "
                                            "WHERE model_version = ?", (predictions.model_version.iloc[0],)).fetchone()
                assert counts == (len(predictions), 200)
                assert connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def analyze(root):
    evidence = root / "docs/evidence"
    exports = root / "data/exports"
    comparison = pd.read_csv(exports / "model_comparison.csv")
    test = comparison.loc[
        comparison.evaluation.eq("official test endpoints") & comparison.reference.eq("capped")
    ].copy()
    cv = comparison.loc[comparison.evaluation.eq("GroupKFold mean")]
    held = comparison.loc[comparison.evaluation.eq("held-out engine endpoints")]
    points = pd.read_csv(exports / "rul_predictions_last_cycle.csv")
    forecasts = pd.read_csv(exports / "rul_predictions.csv")
    champions = json.loads((exports / "champions.json").read_text(encoding="utf-8"))
    points["absolute_error_capped"] = points.error_capped.abs()
    worst = (points.sort_values(["subset", "absolute_error_capped", "engine_id"], ascending=[True, False, True])
             .groupby("subset", sort=True).head(10).copy())
    worst.to_csv(exports / "worst_10_engines_per_subset.csv", index=False, float_format="%.8g")
    points["rul_band"] = pd.cut(points.true_rul_capped, [-1, 29, 75, 125], labels=WINDOWS)
    band = (points.groupby(["subset", "rul_band"], observed=True)
            .agg(engines=("engine_id", "size"), mae=("absolute_error_capped", "mean"),
                 bias=("error_capped", "mean"), over_by_gt20=("error_capped", lambda values: int((values > 20).sum())))
            .reset_index())
    band.to_csv(exports / "error_by_rul_band.csv", index=False, float_format="%.8g")
    assert len(forecasts) == 29_692 and len(points) == 200
    assert forecasts.predicted_rul.between(0, 125).all()

    metadata = pd.read_csv(root / "data/input/sensor_metadata.csv").set_index("sensor_id")
    importance = pd.read_csv(exports / "permutation_importance.csv")
    sensor_id = importance.feature.str.extract(r"^s(\d+)_")[0].astype(float)
    importance["symbol"] = sensor_id.map(metadata.symbol).fillna("cycle")
    importance["component"] = sensor_id.map(metadata.component).fillna("Engine operating history")
    importance.to_csv(exports / "permutation_importance_mapped.csv", index=False, float_format="%.8g")

    audit = pd.read_csv(exports / "split_audit.csv")
    assert audit.overlap.eq(0).all()
    table_figure(audit.rename(columns={"subset":"Subset", "split":"Check", "fit_engines":"Fit engines",
                                      "eval_engines":"Evaluation engines", "overlap":"Shared engines"}),
                 "Engine-level split audit", "The official test split was held outside the development loop.",
                 evidence / "w3_no_overlap.png", [.34, .16, .18, .16, .16])

    merged = test.merge(cv[["subset", "model", "rmse", "mae", "r2", "nasa_score"]],
                        on=["subset", "model"], suffixes=("", "_cv"))
    view = pd.DataFrame({
        "Subset": merged.subset, "Candidate": merged.model,
        "CV RMSE / MAE": [f"{rmse:.2f} / {mae:.2f}" for rmse, mae in zip(merged.rmse_cv, merged.mae_cv)],
        "CV R² / NASA": [f"{r2:.3f} / {score:,.0f}" for r2, score in zip(merged.r2_cv, merged.nasa_score_cv)],
        "Test RMSE / MAE": [f"{rmse:.2f} / {mae:.2f}" for rmse, mae in zip(merged.rmse, merged.mae)],
        "Test R² / NASA": [f"{r2:.3f} / {score:,.0f}" for r2, score in zip(merged.r2, merged.nasa_score)],
        "Late >20": merged.over_by_gt20_pct.map(lambda p: f"{p:g}%"),
    })
    table_figure(view, "RUL model comparison · capped target benchmark",
                 "CV is the mean across five development folds. Test uses one endpoint for each NASA engine.",
                 evidence / "w3_model_comparison.png", [.08, .24, .14, .14, .15, .15, .10])

    fig, axes = plt.subplots(2, 2, figsize=(11, 8), layout="constrained")
    for row, subset in enumerate(SUBSETS):
        group = points.loc[points.subset.eq(subset)]
        ax = axes[row, 0]
        ax.scatter(group.true_rul_capped, group.predicted_rul, s=19, alpha=.67, color="#187d82")
        ax.plot([0, 125], [0, 125], linestyle="--", linewidth=1, color="#475b70")
        ax.set(xlim=(0, 128), ylim=(0, 128), xlabel="Actual RUL capped at 125 (cycles)",
               ylabel="Predicted RUL (cycles)", title=f"{subset} · {champions[subset]['model']}")
        ax.grid(alpha=.18)
        summary = band.loc[band.subset.eq(subset)]
        ax = axes[row, 1]
        bars = ax.bar(summary.rul_band.astype(str), summary.mae, color="#4389a0")
        ax.bar_label(bars, labels=[f"{mae:.1f} · n={n}" for mae, n in zip(summary.mae, summary.engines)],
                     padding=3, fontsize=9)
        ax.set(ylim=(0, max(summary.mae) * 1.25), xlabel="Actual RUL band (cycles)",
               ylabel="Mean absolute error (cycles)", title=f"{subset} · Error by RUL band")
        ax.grid(axis="y", alpha=.20)
    fig.suptitle("Official test endpoints · One prediction per engine")
    fig.savefig(evidence / "w3_pred_vs_actual.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(14, 7), layout="constrained", sharex=True)
    for ax, subset in zip(axes, SUBSETS):
        top = importance.loc[importance.subset.eq(subset)].nlargest(15, "mean_rmse_increase").iloc[::-1]
        labels = top.feature + " · " + top.symbol
        ax.barh(labels, top.mean_rmse_increase, xerr=top.std_rmse_increase,
                color="#267e82", alpha=.85, error_kw={"elinewidth": 1, "alpha": .55})
        ax.set(title=f"{subset} · {champions[subset]['model']}", xlabel="RMSE rise when permuted (cycles)")
        ax.axvline(0, linewidth=.7, color="#526777")
    fig.suptitle("Permutation importance on held-out training engines")
    fig.savefig(evidence / "w3_importance.png", dpi=150)
    plt.close(fig)
    write_evaluation(root, test, cv, held, comparison, points, champions, band, importance, worst)
    return forecasts


def write_evaluation(root, test, cv, held, all_metrics, points, champions, band, importance, worst):
    text = """# Week 3 model evaluation

The reference target is NASA remaining useful life capped at 125 flight cycles. FD001 and FD003 were modeled independently. The full test trajectories support dashboard history. Benchmark metrics use only the last observed cycle per official test engine.

## Validation design

- A seeded engine-level split gives 80 development and 20 held-out training engines per subset. Five GroupKFold folds inside the development split keep engines disjoint.
- Each Random Forest and HistGradientBoosting search evaluated 25 configurations. The Ridge baseline uses alpha 10. A separate HistGradientBoosting control uses uncapped training targets and the capped variant's selected hyperparameters to isolate the target definition.
- For champion selection, test each candidate at five predetermined partial-history cycles per held-out engine. The capped candidate with the lowest held-out RMSE wins, with NASA score used to break ties. After selection, refit on all 100 official training engines.
- Inverse the reversible Week 2 feature scaling on FD001 and FD003, which each have one operating condition. Use a prespecified set of 14 common sensors. Only Ridge fits a new standardization step, inside its training pipeline. Windows and historical offsets stay within engine and use only observed cycles. No RUL labels, lifetime, split markers or end-of-series indicators enter features.
- Official endpoint RUL files are opened after both champions are fixed. Use NASA score to penalize overestimation more heavily. A late estimate is a positive prediction error.

## Model comparison

The table reports capped-reference scores. CV is a mean across folds and uses the development rows. The pseudo-endpoint validation and official-test values describe different samples. The sum-based NASA score is comparable between models within the same subset and evaluation regime.

| Subset | Candidate | CV RMSE | Held-out RMSE | Test RMSE | Test MAE | Test R² | Test NASA score | Late by >20 cycles |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
"""
    for item in test.itertuples():
        a = cv.loc[cv.subset.eq(item.subset) & cv.model.eq(item.model)].iloc[0]
        b = held.loc[held.subset.eq(item.subset) & held.model.eq(item.model)].iloc[0]
        text += (f"| {item.subset} | {item.model} | {a.rmse:.2f} | {b.rmse:.2f} | {item.rmse:.2f} | "
                 f"{item.mae:.2f} | {item.r2:.3f} | {item.nasa_score:.1f} | {item.over_by_gt20_pct:.1f}% |\n")
    text += """
## Acceptance checks

| Subset | Preselected champion | Test RMSE minimum | Test MAE and R² minimum | Improvement over Ridge | Late by >20 cycles | Lowest test NASA score |
| --- | --- | --- | --- | --- | --- | --- |
"""
    for subset in SUBSETS:
        t = test.loc[test.subset.eq(subset)]
        champion = champions[subset]["model"]
        winner = t.loc[t.model.eq(champion)].iloc[0]
        ridge = t.loc[t.model.eq("Ridge")].iloc[0]
        improvement = (1 - winner.rmse / ridge.rmse) * 100
        limit = 22 if subset == "FD001" else 24
        status = lambda passed: "met" if passed else "missed"
        maer2 = (f"{winner.mae:.2f} ≤ 17 {status(winner.mae <= 17)} and R² {winner.r2:.3f} ≥ 0.70 {status(winner.r2 >= .70)}"
                 if subset == "FD001" else "—")
        text += (f"| {subset} | {champion} | {winner.rmse:.2f} vs ≤{limit} ({status(winner.rmse <= limit)}) "
                 f"| {maer2} | {improvement:.1f}% vs ≥20% ({status(improvement >= 20)}) "
                 f"| {winner.over_by_gt20_pct:.1f}% vs ≤15% ({status(winner.over_by_gt20_pct <= 15)}) "
                 f"| {status(winner.nasa_score == t.nasa_score.min())} |\n")

    text += "\n## Uncapped-target control and error analysis\n\n"
    for subset in SUBSETS:
        sub = all_metrics.loc[all_metrics.subset.eq(subset)
                              & all_metrics.evaluation.eq("official test endpoints")
                              & all_metrics.reference.eq("raw")]
        raw_variant = sub.loc[sub.model.eq("HistGradientBoosting (raw target)")].iloc[0]
        capped_variant = sub.loc[sub.model.eq("HistGradientBoosting")].iloc[0]
        group = points.loc[points.subset.eq(subset)]
        hit = group.true_rul_capped.between(group.rul_lower, group.rul_upper).mean()
        sub_worst = worst.loc[worst.subset.eq(subset)].iloc[0]
        near = band.loc[band.subset.eq(subset) & band.rul_band.eq("<30")].iloc[0]
        late = int((group.error_capped > 20).sum())
        top = importance.loc[importance.subset.eq(subset)].nlargest(3, "mean_rmse_increase")
        names = ", ".join(f"{it.feature} ({it.symbol}, {it.component})" for it in top.itertuples())
        text += (f"- **{subset}.** Against raw truth, HistGradientBoosting trained on raw targets scored "
                 f"{raw_variant.rmse:.2f} RMSE versus {capped_variant.rmse:.2f} when trained on capped targets. "
                 f"The selected model overestimated by more than 20 capped cycles on {late} of 100 test engines. "
                 f"For the {int(near.engines)} engines with actual RUL under 30, MAE was {near.mae:.2f} cycles. "
                 f"The largest capped error was {sub_worst.absolute_error_capped:.2f} cycles on {sub_worst.engine_id}. "
                 f"The descriptive 90th-percentile held-out error band covered {hit:.0%} of official endpoints. "
                 f"Highest permutation importance came from {names}.\n")
    text += """
The error band comes from the absolute residuals at the held-out pseudo-endpoints and is a descriptive historical margin. Correlated sensor features can share or mask importance. The two simulated fault modes in FD003 can produce different sensor patterns.

## Supporting evidence

- [No engine overlap](evidence/w3_no_overlap.png)
- [CV and official test comparison](evidence/w3_model_comparison.png)
- [Predicted vs actual and errors by RUL band](evidence/w3_pred_vs_actual.png)
- [Top 15 permuted features per subset](evidence/w3_importance.png)
- [Worst ten engines per subset](../data/exports/worst_10_engines_per_subset.csv)
- [All comparison metrics](../data/exports/model_comparison.csv)
"""
    (root / "docs/model_evaluation.md").write_text(text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--sqlite-base", type=Path)
    options = parser.parse_args()
    predictions = analyze(options.root)
    if options.sqlite_base:
        print(import_predictions(options.root, options.sqlite_base, predictions))


if __name__ == "__main__":
    main()
