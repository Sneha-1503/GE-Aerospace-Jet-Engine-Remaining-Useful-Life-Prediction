# Turbofan RUL and fleet health

This internship project estimates remaining useful life in flight cycles and ranks NASA C-MAPSS test engines for inspection review in a simulation. The complete archives span ingestion, SQLite, model validation and the Week 4 fleet health report.

## Tool Path

Python 3.12, pandas, SQLite and scikit-learn perform preparation, storage and modeling. Power BI Desktop is the native report target. An offline HTML preview implements the three pages for review outside Desktop.

## Open the report

Extract the Power BI ZIP and keep both project subfolders next to Fleet Health.pbip. Open that project in a current Windows Power BI Desktop version supporting Power BI Projects and the enhanced PBIR report format. If the model initially opens without rows, select **Refresh** to load the embedded data. Then use **Save As** to create a PBIX if required. The tested browser preview is available in dashboard/fleet_health_preview.html.

- **Fleet Overview** shows engine count, count under the selected threshold, mean predicted RUL and pooled model RMSE against **raw** NASA RUL. At the default 30-cycle cutoff the fleet totals are 200 monitored, 44 flagged, 75.30 mean predicted cycles and 12.50 cycles raw-reference RMSE. The capped-reference benchmark is 10.99 cycles pooled.
- **Degradation Analysis** compares actual-RUL cohorts from training trajectories in 25-cycle bins and presents held-out permutation importance. S11 is the default sensor.
- **Priority Maintenance Queue** defaults to strictly below 30 predicted cycles. Select another limit or the full fleet, or click a row to inspect its predictions and sensor history. From the Power BI overview engine lookup, use **Drill through → Priority Maintenance Queue** to carry an engine into the queue page. The browser preview opens the detail directly on clicking the engine ID.

Screenshots show the browser preview using the same reconciled data. The Power BI project files were checked against Microsoft’s PBIP/PBIR schemas, and the embedded model data, relationships and field references were checked separately. Windows Power BI Desktop was unavailable in the build environment, so opening, refreshing, interacting with the native visuals and exporting PBIX are pending Desktop verification. No external report was published.

## Reproduce the analysis

Install requirements and run the four notebooks in order. Read the individual notebooks and the Week 1–3 notes for input assumptions. Notebook 02 depends on the cleaned dataset from Notebook 01. Notebook 03 rebuilds the Week 2 database and full feature CSV. Notebook 04 can replay the finished results or retrain from the FD001/FD003 feature extract. The final Week 3 SQLite database extends the Week 2 schema with predictions. To rebuild that final database, first run Notebook 03, then run src/build_report.py with --sqlite-base pointing to data/engine_telemetry.db. To refresh the Power BI source and HTML preview from the updated predictions, run:

    python src/build_dashboard_data.py
    python src/build_powerbi.py
    python src/build_dashboard_preview.py

The project consolidates 12 NASA data files. The raw archive was obtained on 9 December 2026. The raw file hashes are listed in [checksums.txt](data/raw/checksums.txt). The 26-column range, engine-cycle continuity, smoothing and labeled RUL checks are included in the evidence. FD004 uses actual parsed counts (249 train and 248 test), which differ from the bundled documentation.

## Deliverables

| Stage | Files |
| --- | --- |
| Week 1 | [Ingestion](notebooks/01_ingest_clean.ipynb), [EDA](notebooks/02_sensor_eda.ipynb), [sensor selection](docs/sensor_selection.md), [data dictionary](docs/data_dictionary.md), cleaned Parquet |
| Week 2 | [Database notebook](notebooks/03_load_database.ipynb), [schema and queries](sql/), [ERD](docs/erd.png), model feature export |
| Week 3 | [Model notebook](notebooks/04_modeling.ipynb), [evaluation](docs/model_evaluation.md), fitted model bundles, full and endpoint predictions, SQLite prediction table |
| Week 4 | [Dashboard project](dashboard/PowerBI/), [model card](docs/model_card.md), [12-slide presentation](docs/final_presentation.pdf), [assumptions](docs/assumptions_log.md), local tagged source release |

## Evidence

- Week 1 — [parse check](docs/evidence/w1_parse_check.png), [variance](docs/evidence/w1_variance.png), [smoothing](docs/evidence/w1_smoothing.png), [RUL labels](docs/evidence/w1_rul_labels.png)
- Week 2 — [row counts](docs/evidence/w2_rowcounts.png), [health states](docs/evidence/w2_health_states.png), [window features](docs/evidence/w2_window_features.png)
- Week 3 — [engine split](docs/evidence/w3_no_overlap.png), [model comparison](docs/evidence/w3_model_comparison.png), [predicted versus actual](docs/evidence/w3_pred_vs_actual.png), [permutation importance](docs/evidence/w3_importance.png)
- Week 4 — [KPI reconciliation](docs/evidence/w4_kpi_reconciliation.png), [fleet overview](docs/evidence/w4_page1.png), [degradation analysis](docs/evidence/w4_page2.png), [queue](docs/evidence/w4_page3.png), [filtered queue](dashboard/screenshots/w4_queue_filtered.png), [source history](docs/evidence/w4_commits.png)

The source bundle in release/ carries tag v1.0. It records integration commits made during final assembly. The bundle and the complete-file ZIP serve different purposes. The ZIP includes generated data and database files that exceed the source repository size limit. The project was not pushed to GitHub or published to Power BI Service.

## Findings and limitations

Capped official endpoint RMSE is 11.22 cycles for FD001 and 10.76 for FD003. Both beat Ridge on the fixed test protocol. FD001 improves 26.2%, below the 30% stretch target. S11 static-pressure change and S4 outlet temperature change contribute strong model signal. Only simulation subsets FD001 and FD003 were modeled. The queue and residual bands are for project demonstration and do not support operational aircraft maintenance decisions.

## Tools & References

- NASA PCoE [C-MAPSS jet engine simulated data](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data). Saxena, Goebel, Simon and Eklund (2008), Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation.
- Microsoft [Power BI report project format](https://learn.microsoft.com/power-bi/developer/projects/projects-report) and [semantic model project format](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset).
- ChatGPT assisted with code generation, analysis, validation, dashboard authoring and documentation. The internship brief requires the candidate to understand and explain the work and disclose AI-tool use.
