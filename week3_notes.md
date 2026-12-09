# NASA C-MAPSS · Week 3

This package contains the FD001 and FD003 remaining useful life (RUL) models, reproducible notebook, validation and test metrics, and official test fleet estimates.

| File | Contents |
| --- | --- |
| notebooks/04_modeling.ipynb | Training, evaluation and review workflow |
| docs/model_evaluation.md | Model comparison, leakage checks, acceptance criteria, worst errors and permutation importance |
| models/rul_model.joblib | Per-subset champions and fitted comparison models |
| models/rul_model_FD001.joblib, models/rul_model_FD003.joblib | Separately saved model bundles |
| data/exports/rul_predictions.csv | Predictions at every observed official test cycle of FD001 and FD003 |
| data/exports/rul_predictions_last_cycle.csv | One endpoint per official test engine for benchmark reporting and the Week 4 queue |
| data/exports/model_comparison.csv | Capped-reference CV and holdout metrics plus capped/raw official endpoint metrics |
| data/engine_telemetry_week3.db | Week 2 database plus the predictions table and fleet_latest_predictions view |

## Run locally

Install the pinned packages with Python 3.12.

    python -m pip install -r requirements.txt
    python -m jupyter lab

Open the Week 3 notebook and run all cells to inspect the supplied outputs. Set RETRAIN to True to repeat the 100 randomized configurations across both subsets and algorithms, each evaluated by five grouped folds. The full search takes several minutes and depends on the machine. The verified extract of the Week 2 feature export is under data/input/. The raw NASA archive contains the official endpoint labels and is opened by the training pipeline only after champion selection.

To reconstruct the feature extract from the complete Week 2 CSV, run src/train_models.py with --week2-csv and its local path. To rebuild the SQLite predictions database, pass the original Week 2 database path as --sqlite-base to src/build_report.py.

## Metric and prediction definitions

The preselected champions train on RUL capped at 125 cycles. The main benchmark compares endpoint predictions with capped truth. Both raw and capped truth and corresponding signed errors are available. Positive error means RUL was overestimated. Use error_capped with the capped benchmark. Historical error margins describe held-out training engine residuals. Select is_last_cycle = 1 for a current fleet snapshot. Health state and rank derive from predicted RUL.

The input schema is the Week 2 engineered feature CSV. Use prepare_features in src/train_models.py and the packaged condition statistics before predicting. The pipeline uses FD001 and FD003. Load joblib files only from sources you trust.

## Tools & References

Tool path uses Python, scikit-learn and SQLite. NASA Prognostics Center of Excellence, C-MAPSS turbofan degradation simulation. Saxena, Goebel, Simon and Eklund (2008), *Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation*.

ChatGPT assisted with the code, experiments, and documentation. The internship brief asks you to disclose AI assistance and independently explain the work.
