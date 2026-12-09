# Model Card — Turbofan Remaining Useful Life

**Model version** week3-v1 · **Project release** v1.0 · **Date** 9 December 2026 · **Maintainer** C-MAPSS internship project

## 1. Purpose

Estimate remaining useful life (RUL), in flight cycles, and rank simulated test engines for inspection review. The Week 4 dashboard shows each engine at its last observed cycle and lets a reviewer inspect the preceding sensor and prediction trajectories.

## 2. Use boundaries

The model is a simulation and methods prototype. It is unsuitable for dispatch, airworthiness, life extension, maintenance scheduling, or any other operational decision about real aircraft. Data, failure definitions, thresholds, sensor channels and uncertainties would require independent domain validation before any operational use.

## 3. Dataset and scope

NASA PCoE C-MAPSS turbofan simulations, Saxena, Goebel, Simon and Eklund (2008). The data preparation and database cover FD001 through FD004. The fitted model and dashboard cover FD001 and FD003, with 100 training engines and 100 official test engines each. FD001 simulates one fault mode, and FD003 simulates two. Both have one operating condition. The 200 official test traces contain 29,692 observed cycles. NASA test labels represent true remaining life at the last observed cycle.

## 4. Inputs

The models use 59 candidate columns built from 14 retained sensors and observed flight cycle. For both subsets, the pipeline reverses the Week 2 single-condition affine scaling to physical units before computing causal offsets. Inputs include the trailing 10-cycle mean, change relative to the first 10 available readings or 15 observed cycles earlier, and selected 20-cycle means, 10-cycle standard deviations and slopes, and exponential means. Sensor selection is fixed across the two subsets. Week 1 flagged flatlines, with additional exclusions made to form the common 14-sensor set. RUL labels, engine ID, future observations and final cycle are excluded from the feature matrix.

## 5. Target

Raw training RUL is the run-to-failure cycle minus current cycle. Capped RUL is min(raw RUL, 125). The cap limits the influence of long early-life intervals and bounds the champion predictions to 0–125 cycles. The evaluation reports capped-reference results and separately reports uncapped reference and uncapped-target ablation results.

## 6. Training and validation

A seeded engine-level split assigns 80 development and 20 held-out training engines per subset. Five GroupKFold folds tune Random Forest and histogram gradient boosting, with 25 randomized settings per algorithm and subset. Ridge provides the linear baseline. Selection uses RMSE on five predetermined partial-history endpoints per held-out engine. The winning capped-target models are refitted on all 100 official training engines per subset before opening the NASA test labels. No engine overlaps were found.

| Parameter | FD001 | FD003 |
| --- | ---: | ---: |
| Estimator | Histogram gradient boosting | Histogram gradient boosting |
| Iterations | 150 | 100 |
| Learning rate | 0.075 | 0.055 |
| Maximum leaf nodes | 17 | 35 |
| Minimum samples per leaf | 65 | 40 |
| Maximum feature proportion | 0.85 | 0.40 |
| L2 regularization | 4.00 | 0.25 |
| Random seed | 42 | 42 |

## 7. Official endpoint performance

Each row uses the last observed cycle from 100 test engines and the same capped reference for every compared model.

| Subset | RMSE (cycles) | MAE (cycles) | R² | NASA score | Overestimate >20 cycles | RMSE improvement vs Ridge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FD001 | 11.22 | 8.14 | 0.922 | 186.8 | 5% | 26.2% |
| FD003 | 10.76 | 7.48 | 0.925 | 208.9 | 6% | 32.9% |

The Power BI overview card follows the DOCX KPI and uses **raw NASA RUL** as its reference. It reports 12.50 cycles RMSE pooled across the 200 engines (FD001 12.44, FD003 12.57), computed directly from the exported capped champion predictions and raw labels. The degradation page includes the capped benchmark separately.

## 8. Failure modes and residuals

Near failure, actual capped RUL <30 cycles, FD001 MAE is 2.89 cycles over 25 engines and FD003 MAE is 3.00 over 20. At 76–125 actual cycles, MAE rises to 11.35 and 10.12 respectively. Signed prediction errors are slightly positive on average (0.51 and 1.88 capped cycles). The worst absolute errors are 33.35 cycles for FD001_test_67 and 36.50 for FD003_test_54. The at-least-30% improvement stretch target was missed for FD001, and the ≥20% minimum was met for both subsets.

The reported band uses the 90th percentile of absolute held-out pseudo-endpoint residuals, clipped to the model’s 0–125 range. Its test endpoint coverage was 96% in FD001 and 86% in FD003. It summarizes historical error. It provides no calibrated engine-specific coverage guarantee.

## 9. Explainability

Held-out permutation importance ranks the HPC static-pressure change relative to the first 10 observations (S11 / Ps30), observed flight cycle, and the LPT outlet temperature change (S4 / T50) highest in both subsets. Importance is associational, can be split among correlated inputs, and does not identify the failed component.

## 10. Known limitations

Simulated engines and fixed fault modes represent a narrow population. The score has a 125-cycle ceiling, and retrospective evaluation cannot establish real-world performance or calibrated uncertainty. The nominal 30-cycle queue cut is an adjustable review parameter. Health bands use fixed <30 and ≤75 cutoffs so labels remain comparable across queue settings. No models were fitted for FD002 or FD004.

## 11. Reproducibility and ownership

Source extract, model pipeline, seed, split membership, individual model bundles and verified prediction files accompany the project. See [evaluation details](model_evaluation.md) and the [source and tool notes](../README.md). The source release carries the local tag v1.0.
