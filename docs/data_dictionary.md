# Clean telemetry data dictionary

One row per engine per observed flight cycle. The unique key is `(engine_id, time_in_cycles)`. Unit numbers start at one and repeat across subsets and splits. This Parquet has 75 fields.

| Field | Meaning |
| --- | --- |
| engine_id | Composite key, for example `FD001_train_17` |
| subset | C-MAPSS subset, FD001 through FD004 |
| split | Official NASA split, train or test |
| unit_number | NASA unit number within the subset and split |
| time_in_cycles | Observed flight cycle, starting at one |
| op_setting_1, op_setting_2, op_setting_3 | Original settings for altitude, Mach and throttle resolver angle |
| op_condition | Subset-local ID for a rounded operating settings tuple. See operating_conditions.csv. |
| rul_raw | True RUL in flight cycles. For test rows, the final observed cycle retains the given endpoint RUL. |
| rul_capped_125 | Minimum of raw RUL and 125 |
| health_state | Critical below 30 raw RUL, Warning from 30 through 75, Healthy above 75 |
| sensor_1 through sensor_21 | Measurements in original units for sensors retained in the row's subset |
| sensor_N_z | Condition-adjusted z-score. The mean and population standard deviation are fitted using that subset's training rows in the same operating condition. |
| sensor_N_z_smooth | Causal trailing mean of the last ten normalized readings within the engine. Early rows use all available readings. |

Dropped sensor fields are null within the affected subset across the raw, z-score and smoothed versions. Raw unmodified values are preserved in the NASA archive. Inspect [flatline_decisions.csv](evidence/flatline_decisions.csv) before selecting model inputs. For a retained channel with zero spread in one operating condition, the normalized value for that condition is zero. Both RUL fields and health_state are derived labels and must be excluded from prediction inputs.

## Sensor metadata

Symbols and units follow the project brief's sensor appendix. LPC/HPC denote the low- and high-pressure compressors. LPT/HPT denote the low- and high-pressure turbines.

| Field | Symbol | Measurement | Unit | Dropped in |
| --- | --- | --- | --- | --- |
| sensor_1 | T2 | Total temperature at fan inlet | °R | FD001, FD002, FD003, FD004 |
| sensor_2 | T24 | Total temperature at LPC outlet | °R | None |
| sensor_3 | T30 | Total temperature at HPC outlet | °R | None |
| sensor_4 | T50 | Total temperature at LPT outlet | °R | None |
| sensor_5 | P2 | Pressure at fan inlet | psia | FD001, FD002, FD003, FD004 |
| sensor_6 | P15 | Total pressure in bypass duct | psia | FD001 |
| sensor_7 | P30 | Total pressure at HPC outlet | psia | None |
| sensor_8 | Nf | Physical fan speed | rpm | None |
| sensor_9 | Nc | Physical core speed | rpm | None |
| sensor_10 | epr | Engine pressure ratio (P50/P2) | – | FD001 |
| sensor_11 | Ps30 | Static pressure at HPC outlet | psia | None |
| sensor_12 | phi | Ratio of fuel flow to Ps30 | pps/psi | None |
| sensor_13 | NRf | Corrected fan speed | rpm | None |
| sensor_14 | NRc | Corrected core speed | rpm | None |
| sensor_15 | BPR | Bypass ratio | – | None |
| sensor_16 | farB | Burner fuel-air ratio | – | FD001, FD003 |
| sensor_17 | htBleed | Bleed enthalpy | – | None |
| sensor_18 | Nf_dmd | Demanded fan speed | rpm | FD001, FD002, FD003, FD004 |
| sensor_19 | PCNfR_dmd | Demanded corrected fan speed | rpm | FD001, FD002, FD003, FD004 |
| sensor_20 | W31 | HPT coolant bleed | lbm/s | None |
| sensor_21 | W32 | LPT coolant bleed | lbm/s | None |
