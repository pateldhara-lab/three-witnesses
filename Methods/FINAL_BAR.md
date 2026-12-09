# Final Q1 analyses: pre-specified plan and bar

Author: Dhara Patel (methods lane)
Date written: 8 December 2026
Commit this file on its own, before the commit that adds the results (see README, "Final Q1 analyses").

Terms follow the team glossary (v5, 4 December 2026). Terms proposed for v6 are marked *(v6)*.

## Disclosure: what I had seen before writing this
- Report 2 in full, including Table 3 (noise-to-signal ratios with the Fitted lags) and the 18-scenario results.
- The side-by-side table and the EDA. I had not computed any Pair residual, any Joint lag, any Three cornered hat
  or any of the results below.
- The four analyses are the "Next" items of Report 2 (4.1): (i) fit the error distribution to real residuals and
  repeat the scenario study, (ii) run a planted-error test on the real table, (iii) choose the lag jointly,
  (iv) a fourth record. Item (iv) is not run: no source in the table measures the same True flow (see section 6).

## Fixed for every analysis
- Three record window, January 2019 to December 2024. Flags `missing` and `known_source_error` blank a month in
  all three records, as in Report 2.
- Bootstrap: Block bootstrap, 500 resamples, blocks of 6 months, 90% Bootstrap interval.
- Seeds: 20261208 plus the index of the analysis (A = 0 ... F = 5), plus a country index where needed.

## A. Pair residuals and the Fitted noise *(v6)*
- Log ratio of record x against record y: g = 100 ln(x / y), for the three pairs Ship/Exporter, Importer/Exporter,
  Importer/Ship, with the importer aligned by the Fitted lags of the side-by-side table. A month where either value
  is zero or missing is left out.
- Pair residual *(v6)*: u = g minus that calendar year's mean of g, in years with at least 6 months.
- Fitted noise *(v6)*, one shape for all records, written as a formula:

      noise_t = sigma * level_ref * (level_t / level_ref)^beta * eps_t
      eps_t   = phi * eps_(t-1) + sqrt(1 - phi^2) * eta_t,      eta_t ~ Student-t(nu), scaled to variance 1

  - nu (tail weight): maximum-likelihood Student-t fit to all Pair residuals, each standardised by its own pair's sd.
  - phi (persistence): median over country-pairs of the lag-1 autocorrelation of the Pair residuals.
  - beta (volume exponent): 1 + slope of ln(Annual dispersion of the pair) on ln(Exporter size), country-years of
    the Higher SPI group, all three pairs with a pair intercept. beta = 1 means noise proportional to volume,
    beta = 0 constant noise. Clipped to [0, 1].
  - sigma per record and country: from the Three cornered hat (section F).

## B. Scenario study repeated with the Fitted noise shape
- The same 18 scenarios, planted NSR values, seeds and code as Report 2, with the Gaussian white noise replaced by
  the Fitted noise shape (nu, phi, beta from A). The planted NSR keeps its meaning (on the YoY difference series):
  the level noise is scaled by sqrt(2 (1 - phi^12)) instead of sqrt(2).
- Scored against the committed scenario bar (RECOVERY_BAR_scenarios.md, hash 711eb91), unchanged:
  importer and ship Interval coverage >= 80%, |median bias| <= 25%, wrong calls <= 5%.
- Reported next to the Gaussian results, scenario by scenario.

## C. Country twins
- For each exporter: the "truth" is its Exporter record smoothed by a centred 3-month mean (real level, season and
  trend); each record = its Coverage scale x truth + Fitted noise with that country's sigma per record (from F).
  500 simulated datasets, TC with Block bootstrap.
- The planted value of each dataset is its realised NSR on the YoY difference series. Same three checks as B.
- A country's real TC result counts as trustworthy only if its twin passes all three checks.

## D. Joint lag *(v6)* and TC on the real table
- Joint lag: the pair (China lag, EU27 lag), each 0 to 3 months, that maximises the mean of
  corr(YoY importer, YoY exporter) and corr(YoY importer, YoY ship), on export months January 2019 to September
  2024. Ties go to the smaller total lag. The Timing check is applied to it unchanged (sailing ranges from
  Processed/lag_table.csv).
- TC with Block bootstrap at the Joint lag. Robustness: TC at all 16 lag pairs, and the share of pairs in which the
  ship record is estimated cleaner than the importer record.

## E. Real-table planted test
- For each country and record: add independent Gaussian noise to that record's YoY difference series, with variance
  equal to the record's current Noise variance (doubling it); if that is negative or tiny, half of the record's total
  YoY variance. 500 draws. Recovery = (new minus old estimated Noise variance) / added variance.
- Holds if the median recovery is between 0.75 and 1.25 and the median change in the other two records' Noise
  variance is within +-0.25 of the added variance. Also reported: the share of draws in which the estimate rises.

## F. Three cornered hat *(v6)*
- With Pair residual variances V(SE), V(ME), V(MS): exporter = (V(SE) + V(ME) - V(MS)) / 2, importer =
  (V(ME) + V(MS) - V(SE)) / 2, ship = (V(SE) + V(MS) - V(ME)) / 2, in log points squared. The square root is a
  record's typical monthly miss in log points (about percent), including timing differences. Negative = too clean to
  measure (as a Negative variance). Block bootstrap over months for the interval.
- Because each year's mean is removed, a Scale that changes from year to year does not enter. It is a second view of
  the same question on a different transformation, not an independent test: it shares TC's independence assumption.

## Final verdict per country (rule fixed here)
- "Ship record cleaner than Importer record: shown" if, at the Joint lag, the ship 90% interval lies entirely below
  the importer 90% interval, the country's twin passes (C), and the Three cornered hat point estimates rank them the
  same way. "Noisier: shown" is the mirror image. Otherwise "not shown", with the failing part named.
- Exporter record "measurable" if its Noise variance is non-negative in at least 80% of resamples at the Joint lag.

## Section 6. Why no fourth record
A fourth record must measure the same True flow. Splitting the Importer record into China and EU27 gives two series
with different scopes (they do not share one Signal), which breaks the Measurement model. The math of the test
(n(n-3)/2 = 2 spare equations for n = 4) is written up in the report as future work.
