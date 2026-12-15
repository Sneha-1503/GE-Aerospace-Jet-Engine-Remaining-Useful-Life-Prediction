# Sensor selection and smoothing

A channel is removed from a subset when every operating condition is effectively flat, defined as population SD at most 1e-8 or an exact modal reading in at least 98% of training rows. FD002 and FD004 are checked within their six conditions. FD001 and FD003 each have one condition. The three raw operating settings are kept for traceability, including throttle, which is constant in FD001 and FD003.

## Dropped channels by subset

| Subset | Sensor | Flat conditions | Minimum modal share | Maximum within-condition population SD |
| --- | --- | ---: | ---: | ---: |
| FD001 | sensor_1 | 1/1 | 100.00% | 0 |
| FD001 | sensor_5 | 1/1 | 100.00% | 5.3291e-15 |
| FD001 | sensor_6 | 1/1 | 98.03% | 0.001389 |
| FD001 | sensor_10 | 1/1 | 100.00% | 0 |
| FD001 | sensor_16 | 1/1 | 100.00% | 3.4694e-18 |
| FD001 | sensor_18 | 1/1 | 100.00% | 0 |
| FD001 | sensor_19 | 1/1 | 100.00% | 0 |
| FD002 | sensor_1 | 6/6 | 100.00% | 2.2737e-13 |
| FD002 | sensor_5 | 6/6 | 100.00% | 3.5527e-15 |
| FD002 | sensor_18 | 6/6 | 100.00% | 0 |
| FD002 | sensor_19 | 6/6 | 100.00% | 1.4211e-14 |
| FD003 | sensor_1 | 1/1 | 100.00% | 0 |
| FD003 | sensor_5 | 1/1 | 100.00% | 3.5527e-15 |
| FD003 | sensor_16 | 1/1 | 100.00% | 6.9389e-18 |
| FD003 | sensor_18 | 1/1 | 100.00% | 0 |
| FD003 | sensor_19 | 1/1 | 100.00% | 0 |
| FD004 | sensor_1 | 6/6 | 100.00% | 1.1369e-13 |
| FD004 | sensor_5 | 6/6 | 100.00% | 3.5527e-15 |
| FD004 | sensor_18 | 6/6 | 100.00% | 0 |
| FD004 | sensor_19 | 6/6 | 100.00% | 0 |

## Weak individual signals

For each retained channel, calculate per-engine Spearman correlations between its smoothed normalized readings and raw RUL. Flag a channel when the median absolute-direction signal, measured as the absolute value of the median correlation, is below 0.25 or fewer than 70% of valid engines agree with the median sign. These flags guide modeling, where weak individual signals may improve a model in combination with other inputs. No extra sensors are removed on this basis.

| Subset | Retained | Weak flags |
| --- | ---: | --- |
| FD001 | 14 | sensor_14 |
| FD002 | 17 | sensor_14 |
| FD003 | 16 | sensor_6, sensor_7, sensor_12, sensor_15, sensor_20, sensor_21 |
| FD004 | 17 | sensor_6, sensor_7, sensor_10, sensor_12, sensor_15, sensor_20, sensor_21 |

## Causal smoother comparison

Measured across S4, S11 and S12 on the first three FD001 training engines. Each value is the median reduction in RMS first differences across nine engine–sensor pairs. The check uses the early post-warm-up interval as a proxy for noise and does not measure model accuracy.

| Method | Median change reduction | Mean sample age (cycles) |
| --- | ---: | ---: |
| Mean 5 | 80.0% | 2 |
| Mean 10 | 90.6% | 4.5 |
| Mean 20 | 95.2% | 9.5 |
| EWMA 10 | 86.7% | 4.5 |

The trailing 10-cycle mean passed the 85% reduction criterion and reduced more variation than EWMA at the same mean sample age. The 20-cycle average added five cycles of mean sample age and is beyond the brief's allowed rolling window. This choice is exploratory and can be reassessed within the training folds during model development.

## Degradation findings

Compare each engine's mean condition-adjusted smoothed readings in healthy and critical cycles, then take the median change across engines. Agreement counts engines moving in the same direction as the median. The change is in training standard deviation units.

| Subset | Sensor | Median critical minus healthy | Agreement |
| --- | --- | ---: | ---: |
| FD001 | sensor_4 | +1.83 | 100/100 |
| FD001 | sensor_11 | +1.87 | 100/100 |
| FD001 | sensor_12 | -1.85 | 100/100 |
| FD003 | sensor_4 | +1.92 | 100/100 |
| FD003 | sensor_11 | +1.98 | 100/100 |
| FD003 | sensor_12 | -0.33 | 56/100 |

S4 tracks LPT outlet temperature, S11 tracks HPC outlet static pressure and S12 is fuel flow divided by Ps30. Their fitted trends describe simulated wear progression. Feature importance and accuracy are model-stage questions.

See [condition-level evidence](evidence/condition_sensor_statistics.csv), [per-sensor correlations](evidence/sensor_trends.csv), [variance](evidence/w1_variance.png), [smoothing](evidence/w1_smoothing.png), [degradation curves](evidence/degradation_vs_rul.png), and [the health-state comparison](evidence/healthy_vs_critical.png).
