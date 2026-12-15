# Week 3 model evaluation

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
| FD001 | Ridge | 16.02 | 16.66 | 15.22 | 12.59 | 0.856 | 347.2 | 12.0% |
| FD001 | Random Forest | 11.07 | 12.27 | 12.20 | 8.74 | 0.907 | 226.5 | 4.0% |
| FD001 | HistGradientBoosting | 9.89 | 11.42 | 11.22 | 8.14 | 0.922 | 186.8 | 5.0% |
| FD001 | HistGradientBoosting (raw target) | 10.68 | 13.57 | 12.45 | 8.95 | 0.904 | 341.2 | 7.0% |
| FD003 | Ridge | 15.07 | 14.71 | 16.03 | 13.22 | 0.833 | 459.0 | 18.0% |
| FD003 | Random Forest | 10.75 | 9.01 | 12.07 | 8.70 | 0.905 | 270.6 | 5.0% |
| FD003 | HistGradientBoosting | 9.73 | 8.30 | 10.76 | 7.48 | 0.925 | 208.9 | 6.0% |
| FD003 | HistGradientBoosting (raw target) | 11.11 | 8.84 | 12.49 | 8.38 | 0.898 | 351.9 | 10.0% |

## Acceptance checks

| Subset | Preselected champion | Test RMSE minimum | Test MAE and R² minimum | Improvement over Ridge | Late by >20 cycles | Lowest test NASA score |
| --- | --- | --- | --- | --- | --- | --- |
| FD001 | HistGradientBoosting | 11.22 vs ≤22 (met) | 8.14 ≤ 17 met and R² 0.922 ≥ 0.70 met | 26.2% vs ≥20% (met) | 5.0% vs ≤15% (met) | met |
| FD003 | HistGradientBoosting | 10.76 vs ≤24 (met) | — | 32.9% vs ≥20% (met) | 6.0% vs ≤15% (met) | met |

## Uncapped-target control and error analysis

- **FD001.** Against raw truth, HistGradientBoosting trained on raw targets scored 20.69 RMSE versus 12.43 when trained on capped targets. The selected model overestimated by more than 20 capped cycles on 5 of 100 test engines. For the 25 engines with actual RUL under 30, MAE was 2.89 cycles. The largest capped error was 33.35 cycles on FD001_test_67. The descriptive 90th-percentile held-out error band covered 96% of official endpoints. Highest permutation importance came from s11_offset_first10 (Ps30, HPC outlet), flight_cycle (cycle, Engine operating history), s4_offset_first10 (T50, LPT outlet).
- **FD003.** Against raw truth, HistGradientBoosting trained on raw targets scored 26.54 RMSE versus 12.57 when trained on capped targets. The selected model overestimated by more than 20 capped cycles on 6 of 100 test engines. For the 20 engines with actual RUL under 30, MAE was 3.00 cycles. The largest capped error was 36.50 cycles on FD003_test_54. The descriptive 90th-percentile held-out error band covered 86% of official endpoints. Highest permutation importance came from s11_offset_first10 (Ps30, HPC outlet), flight_cycle (cycle, Engine operating history), s4_offset_first10 (T50, LPT outlet).

The error band comes from the absolute residuals at the held-out pseudo-endpoints and is a descriptive historical margin. Correlated sensor features can share or mask importance. The two simulated fault modes in FD003 can produce different sensor patterns.

## Supporting evidence

- [No engine overlap](evidence/w3_no_overlap.png)
- [CV and official test comparison](evidence/w3_model_comparison.png)
- [Predicted vs actual and errors by RUL band](evidence/w3_pred_vs_actual.png)
- [Top 15 permuted features per subset](evidence/w3_importance.png)
- [Worst ten engines per subset](../data/exports/worst_10_engines_per_subset.csv)
- [All comparison metrics](../data/exports/model_comparison.csv)
