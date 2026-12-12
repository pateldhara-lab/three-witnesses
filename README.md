# Three Witnesses

**When exporters, importers and bulk carriers disagree about cargo records, who is right?**

Ben Rutabana and Dhara Patel · DS 5500 capstone · Northeastern University · Sponsor: Prof. Bemis

## Abstract

Each shipment of iron ore is recorded twice. The exporting country publishes the Exporter Record, and the importing country's customs publish the Importer Record. The two should match, but they often do not and in practice no record reflects the true amount shipped. We add a third, independent record: the Ship Record, tonnes of cargo that IMF PortWatch estimates from ships' satellite tracking signals. We build one monthly table for five exporters (Australia, Brazil, Liberia, Peru and South Africa) from eight public sources and ask three questions. Q1: how noisy is each record? To answer it we use triple collocation (TC), a statistical technique that estimates the noise in each of three records of one flow without knowing the true flow. We find that the Ship Record is clearly less noisy than the Importer Record in Brazil; elsewhere, overlapping intervals or a shared port scope leave the records unranked. Q2: do exporters with weaker statistical systems disagree more with ships? We find that disagreement follows exporter size, not statistical capacity. Q3: can ships estimate exports before they are published? Yes: the ship-based estimate beats the best simple estimate for all five exporters and it is most useful where the official release comes weeks after the month ends.

## What is in this repository

```
Data/                    Source files as published (not edited): exporter, importer and ship records
Lookups/                 Country, port and lag-start tables that every loader uses
Pipeline/                Eight loader scripts (one per source) and the build script
Tests/                   One test script per loader, plus one for the build script
Processed/               Output of Pipeline/: one clean file per source and the side-by-side table
Q1 Triple Collocation/   Q1: triple collocation estimator, simulation study and their tests
Q2 Capacity Screen/      Q2: the capacity screen
Q3 Nowcast/              Q3: the nowcast
Charts/                  Output of the Q2 and Q3 scripts: one folder per question
```

The data flows one way: `Data/` → `Pipeline/` loaders → `Processed/by_source/` → `Pipeline/build_side_by_side.py` → `Processed/side_by_side.csv` (and the coverage, lag and stability check tables) → `Q1 Triple Collocation/`, `Q2 Capacity Screen/` and `Q3 Nowcast/`. `Processed/` and `Charts/` can be deleted and rebuilt from the steps below.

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
2. **Link, check coverage and fit the lags.** This writes `side_by_side.csv`, `lag_fit.csv`, `lag_table.csv`, `coverage_by_year.csv` and `stability_check.csv` to `Processed/`.
   ```
   python Pipeline/build_side_by_side.py BRA ZAF PER LBR AUS
   ```
3. **Run the tests.** They pin known numbers in each source and check the build step.
   ```
   python -m pytest Tests
   ```
4. **Run Q2 and Q3.** Each script reads `Processed/side_by_side.csv` and writes one chart and one table to its own folder in `Charts/`. The other numbers quoted in the report (Spearman correlations, the expected dispersion line, the matched pair ratio) are printed.
   ```
   python "Q2 Capacity Screen/q2_capacity_screen.py"
   python "Q3 Nowcast/q3_nowcast.py"
   ```

   | Script | Covers | Writes |
   |---|---|---|
   | `Q2 Capacity Screen/q2_capacity_screen.py` | Q2, the capacity screen: annual dispersion of the ship log ratio, expected dispersion by exporter size, dispersion index, matched pair ratio of Liberia to Peru | `Charts/Q2 Capacity Screen/`: `q2_index_strip.png`, `q2_results_by_exporter.csv` |
   | `Q3 Nowcast/q3_nowcast.py` | Q3, the nowcast: each month scored with what was published that day, seasonal naive, monthly naive and ship ratio estimates, skill score with block bootstrap intervals | `Charts/Q3 Nowcast/`: `q3_lead_time.png`, `q3_results_by_exporter.csv` |

## Data

`Data/` holds the unprocessed source files, about 13 MB in total, as they were available online at the time of sourcing. `Data/README.md` lists the publisher, link, retrieval date and units of every source. The table of PortWatch ship records is a snapshot taken on 26 October 2026; the other sources were retrieved between 9 October and 9 November 2026. Later downloads will differ because publishers revise their data.

## Q1 Triple Collocation

`Q1 Triple Collocation/` holds the Q1 code: the triple collocation estimator, the simulated data generator, the block bootstrap, the simulation study and its tests (`cd "Q1 Triple Collocation" && python -m pytest`). It reads `Processed/side_by_side.csv` and nothing else from this repository.
