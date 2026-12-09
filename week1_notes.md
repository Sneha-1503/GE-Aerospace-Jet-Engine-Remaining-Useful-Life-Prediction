# NASA C-MAPSS · Week 1 completion

The project analyzes simulated turbofan degradation as a starting point for remaining useful life (RUL) regression. This package covers Week 1 data preparation and exploratory analysis.

## Run locally

Use Python 3.12 to match the tested environment. From this folder:

```sh
python -m pip install -r requirements.txt
python -m jupyter lab
```

Run all cells in [01_ingest_clean.ipynb](notebooks/01_ingest_clean.ipynb) and then [02_sensor_eda.ipynb](notebooks/02_sensor_eda.ipynb). Each notebook was executed top to bottom in a fresh Python process. Notebook 01 rebuilds the clean Parquet from the included archive. Notebook 02 regenerates the training-only EDA and supporting evidence.

## Tool path

Python for ingestion, cleaning and modeling. SQLite for the Week 2 SQL work and Power BI Desktop for the Week 4 dashboard.

## Data and checks

| Subset | Training engines | Test engines | Training cycles | Test cycles | Operating conditions |
| --- | ---: | ---: | ---: | ---: | ---: |
| FD001 | 100 | 100 | 20,631 | 13,096 | 1 |
| FD002 | 260 | 259 | 53,759 | 33,991 | 6 |
| FD003 | 100 | 100 | 24,720 | 16,596 | 1 |
| FD004 | 249 | 248 | 61,249 | 41,214 | 6 |

The verified output is [telemetry_clean.parquet](data/processed/telemetry_clean.parquet), with 265,256 rows across 1,416 engines. Capped and raw RUL labels, health states and normalized trailing averages are included. The FD004 counts here reflect the archive. See the [assumptions log](docs/assumptions_log.md).

- [Data dictionary](docs/data_dictionary.md)
- [Sensor selection and degradation findings](docs/sensor_selection.md)
- [Parse checks](docs/evidence/w1_parse_check.png), [variance](docs/evidence/w1_variance.png), [smoothing](docs/evidence/w1_smoothing.png), and [RUL label checks](docs/evidence/w1_rul_labels.png)
- [Raw file checksums](data/raw/checksums.txt) and [cleaned file checksum](data/processed/telemetry_clean.sha256)

Before model validation, recompute fitted statistics using only fitting engines for each fold. Exclude both RUL fields and the derived health state from features. The SQL database, model validation, and fleet dashboard are separate milestones in the project brief.

## Tools & References

The original archive was downloaded on December 9, 2026 from the [NASA Open Data Portal](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data). Cite NASA PCoE and Saxena, Goebel, Simon, and Eklund (2008), *Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation*, PHM 2008.

ChatGPT assisted with the source audit, notebook code, exploratory analysis, and documentation. The internship brief requires independent authorship for submission. Use this package to reproduce and understand the analysis and disclose AI assistance according to the brief.
