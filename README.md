# Three Witnesses

**When exporters, importers and bulk carriers disagree about cargo records, who is right?**

Ben Rutabana and Dhara Patel · DS 5500 capstone · Northeastern University · Sponsor: Prof. Bemis

## Abstract

Maritime trade datasets rest on two customs records of the same exchange, which in theory match and in practice do not reconcile. A third primary source (i.e. witness) exists: ship-based AIS signals. We test whether this record shows how far each record is from the true volume (a blind value), using triple collocation (TC) on iron ore for five exporters from 2019 to 2024. We standardize eight sources into one monthly table of three records, validate TC on simulated data and apply it to year-over-year changes. With 57 to 59 rows per country. Only Australia and Brazil keep a steady scale across records. A baseline test finds that ship tonnage estimates the exporter's monthly tonnage 12% to 66% better than the better of two simple estimates in every country and period. We propose two upgrades: fixing the rules on 2020 to 2021 data before scoring from 2022, and a block-bootstrap range on each gain.

## What is in this repository

```
Data/        Source files as published (not edited): exporter, importer and ship records
Lookups/     Country, port and lag-start tables that every loader uses
Pipeline/    Eight loader scripts (one per source) and the build script
Tests/       One test script per loader, plus one for the build script
EDA/         Three scripts behind the charts and numbers in the presentations and reports
Methods/     Simulation study and triple collocation code (src, scripts, tests, results)
Processed/   Output of Pipeline/ (clean file per source, the side-by-side table)
Charts/      Output of EDA/ (PNG and CSV)
```

The data flows one way: `Data/` → `Pipeline/` loaders → `Processed/by_source/` → `Pipeline/build_side_by_side.py` → `Processed/side_by_side.csv` (and the coverage, lag and steadiness tables) → `EDA/` and `Methods/`. `Processed/` and `Charts/` can be deleted and rebuilt from the steps below.

## Reproduce the results

Python 3.11 is the tested version.

```
pip install -r requirements.txt
```

Run every command from the repository root. Each script finds its own folders from its location, so the working directory only has to be the root.

1. **Clean the eight sources.** Each loader reads one source from `Data/` and writes one clean file to `Processed/by_source/`. The order does not matter.
   ```
   python Pipeline/loader_australia_exporter.py
   python Pipeline/loader_brazil_exporter.py
   python Pipeline/loader_china_importer.py
   python Pipeline/loader_eu_importer.py
   python Pipeline/loader_liberia_exporter.py
   python Pipeline/loader_peru_exporter.py
   python Pipeline/loader_portwatch_ship.py
   python Pipeline/loader_south_africa_exporter.py
   ```
2. **Link, check coverage and fit the lags.** This writes `side_by_side.csv`, `lag_fit.csv`, `lag_table.csv`, `coverage_by_year.csv` and `steadiness_test.csv` to `Processed/`.
   ```
   python Pipeline/build_side_by_side.py BRA ZAF PER LBR AUS
   ```
3. **Run the tests.** They pin known numbers in each source and check the build step.
   ```
   python -m pytest Tests
   ```
4. **Make the charts and numbers.** Each script writes to `Charts/`. They are split by stage and question, and each one reads only `Processed/` (and `Lookups/`).
   ```
   python EDA/EDA_1.py
   python EDA/EDA_2.py
   python EDA/EDA_3.py
   ```

   | Script | Covers | Writes |
   |---|---|---|
   | `EDA/EDA_1.py` | The data and how it was processed: Brazil in January 2021, coverage, first look at lags and ship share, usual ratio before and after 2022, the pipeline steps | `brazil_jan_2021.csv`, `coverage_summary.csv`, `first_look_*`, `usual_ratio_*`, `report2_figC1_pipeline_steps.png` |
   | `EDA/EDA_2.py` | Q1, how noisy each record is: the worked example and the noise on the real records | `worked_example.csv`, `noise_table.csv`, `noise_real_estimates.png` |
   | `EDA/EDA_3.py` | Q3, guessing the official exporter figure early: the guesses, their gain and error | `guesses_table.csv`, `report2_fig4_ship_guess.png`, `guesses_gain.png`, `guesses_miss.png` |

   Q2 has no script yet.

## Data

`Data/` holds the unprocessed source files, about 13 MB in total, as they were available online at the time of sourcing. `Data/README.md` lists the publisher, link, retrieval date and units of every source. The table of PortWatch ship records is a snapshot taken on 26 October 2026; the other sources were retrieved between 9 October and 9 November 2026. Later downloads will differ because publishers revise their figures.

## Methods

`Methods/` holds the triple collocation estimator, the simulated-data generator, the block bootstrap, the simulation and stress-scenario studies, the real-data results and their tests (`cd Methods && python -m pytest`). It reads its own copies of the side-by-side table and of Brazil's exporter file by destination, kept in `Methods/data/`. See `Methods/README.md` for the file list and the source of each number in the report.
