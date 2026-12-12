# Q1: triple collocation and its evaluation

Code that estimates the error in each of three records of monthly iron-ore exports (the exporter's record, the importers' customs records and ship tracking from IMF PortWatch) with triple collocation (TC), and that tests how well the estimate works. It supports Sections 2.2 and 3.2 and Appendix G of the report.

## Contents

| Path | Purpose |
|---|---|
| `src/triple_collocation.py` | The estimator. Takes three records and returns each record's signal variance, noise variance and noise-to-signal ratio, plus a status (`ok` or `assumptions_broken` with the reasons: negative noise variance, weak link, non-positive signal). |
| `src/table_io.py` | Reads and validates the side-by-side table and builds year-over-year changes per country. |
| `src/fake_data.py` | Simulated records: a known series plus planted noise (the module name predates the report's wording). |
| `src/study.py` | Base simulation study: block bootstrap, 90% ranges and scoring against the pre-set bar. |
| `src/scenarios.py` | Eighteen stress scenarios, each stressing one assumption of the method. |
| `src/lag_sensitivity.py` | Shifts the importer lags and re-estimates. |
| `src/stage2_plant.py` | Planted-error test on the real table. Built and tested, not yet run. |
| `src/eda.py` | Descriptive checks on the table. |
| `src/noise_fit.py` | Pair residuals, the Three cornered hat and the Fitted noise shape (final analyses A and F). |
| `src/joint_lag.py` | Joint lag: China and EU27 lags chosen together against the exporter and ship records (D). |
| `src/real_table_test.py` | Real-table planted test: plant known noise in one real record, check TC charges it there (E). |
| `src/twins.py` | Country twins: real-shaped truth plus Fitted noise, scored against the scenario bar (C). |
| `scripts/run_final.py` | Runs the final analyses A, C, D, E, F and the verdict; writes `results/final/`. |
| `scripts/run_scenarios_fitted.py` | The 18 scenarios repeated with the Fitted noise shape (B). |
| `FINAL_BAR.md`, `FINAL_RESULTS.md` | The plan and bars for the final analyses (written first), and their results in words. |
| `scripts/run_real_data.py` | TC on the five countries with bootstrap ranges. |
| `scripts/run_sensitivity.py` | Lag-ranking shares, January and February added together, matched scope for Brazil, seasonally adjusted levels. |
| `scripts/run_lag_sensitivity.py` | One-month lag shifts for every country. |
| `scripts/run_study.py` | Base simulation study (500 datasets). |
| `scripts/run_scenarios.py` | The stress-scenario study (500 runs per scenario). |
| `tests/` | Automated tests for the estimator, table reader, simulation, scenarios and Stage 2 harness. |
| `RECOVERY_BAR.md`, `RECOVERY_BAR_scenarios.md` | The success criteria for the base study and the scenario study, written before those runs. |
| `data/` | Copies of the two inputs these scripts read: `side_by_side.csv` (identical to `../Processed/side_by_side.csv`) and `brazil_exporter.csv` (Brazil's exports by destination, used for the matched-scope check). |
| `results/` | Outputs of the scripts above. |

## Run

From the repository root:
pip install -r requirements.txt
cd "Q1 Triple Collocation"
python -m pytest
python scripts/run_real_data.py
python scripts/run_sensitivity.py
python scripts/run_lag_sensitivity.py
python scripts/run_study.py
python scripts/run_scenarios.py
python scripts/run_final.py               # final analyses, about 15 seconds
python scripts/run_scenarios_fitted.py    # after run_final.py; about 1 minute

Random seeds are fixed in the scripts: 20261208 for the final analyses, 20261124 for the real-data bootstrap, 20261023 for the base study and 20261109 plus the scenario index for the scenario study, so reruns reproduce the reported numbers.

## Where the report's numbers come from

| Report item | Script | Output |
|---|---|---|
| Table 3 and Figure 3 (noise-to-signal ratios by country) | `run_real_data.py` | `results/real_data/` |
| Lag columns of Table 3 | `run_lag_sensitivity.py` | `results/lag_sensitivity.csv`, `results/lag_sensitivity_report.txt` |
| Section 2.2 (d) and 3.2 sensitivity checks | `run_sensitivity.py` | printed to the terminal |
| Table G1 and Figure 2a (base simulation) | `run_study.py` | `results/study_report.txt`, `results/study_runs.csv` |
| Figure 2b (18 scenarios) | `run_scenarios.py` | `results/scenario_report.txt`, `results/scenario_summary.csv` |

## Scope and limits

- Report 2's simulations use Gaussian white noise. The final analyses fit the noise shape to real Pair residuals
  (`results/final/noise_shape.json`) and repeat the scenarios with it.
- With about 60 usable months per country, the method can rarely separate the ship record's noise from the importers' noise (about 13% of simulated runs in scenario A4).
- The real-table planted test of TC is run (`results/final/planted_test.csv`). The Stage 2 flag detector waits on Ben's rules.

## History

The commit hashes cited in the report for the pre-set bars and the scenario code (`ed2a2b7`, `711eb91`, `a9032d4`) refer to the branch `methods-history`, which holds this code's original development history.
