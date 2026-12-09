# Week 1 assumptions

| Decision | Reason and impact |
| --- | --- |
| Use actual FD004 counts | NASA's catalog and bundled README list 248 training and 249 test engines. The downloaded telemetry has 249 training and 248 test engines with 248 RUL values. Validations use the matching file counts. |
| Keep a common Parquet schema | Mask dropped channels only in the relevant subset. This allows one portable file while preserving channels useful elsewhere. |
| Use rounding for operating conditions | Rounding altitude, Mach and throttle to 0, 2 and 0 decimals gives one tuple each for FD001/FD003 and six each for FD002/FD004. Condition IDs are learned from training tuples. |
| Use trailing 10-cycle smoothing | It met the noise-reduction rule at 4.5 cycles mean sample age on the three-engine example. |
| Normalize for exploratory analysis using the official train split | A later held-out-engine experiment must refit its fitted preprocessing inside each split, using the original archive or data restricted by engine before fitting. |
| Retain weak individual signals for model comparison | Their incremental predictive value can be assessed during Week 3. |

## Week 4

- The overview RMSE card uses raw NASA RUL as specified by the dashboard KPI formula. The capped official benchmark appears separately and uses the same capped champion forecasts.
- Health labels use the fixed 30 and 75 cycle thresholds. The inspection queue defaults to 30 but uses an independent selectable threshold with a strict less-than condition.
- Degradation uses train-only cohorts split by known actual RUL. Within each 25-cycle bin, readings are aggregated per engine before pooling, and sparse cohort bins are omitted.
- The dashboard ships as a native Power BI project with embedded data. Desktop execution and PBIX export could not be verified here.
- The local release history was assembled during handover. It does not represent four calendar weeks of independently timestamped work.
