# Final Q1 results (methods lane)

Dhara Patel, 8 December 2026. The plan and pass bars were written before these runs, in `FINAL_BAR.md`.
Terms follow glossary v5. Terms proposed for v6 are marked *(v6)*. Every number comes from `results/final/`,
produced by `scripts/run_final.py` and `scripts/run_scenarios_fitted.py`.

## Answer to Q1 in plain words
1. We can rank the records in every country, with honest ties, using the rule we announced in Presentation 2:
   one record counts as cleaner than another only if it comes out cleaner in at least 80% of resamples.
   - Australia: Exporter cleanest, then Ship, then Importer. Ship and exporter cover the same two ports, so treat
     the top of this ranking with care.
   - Brazil: Ship cleanest; Exporter and Importer tied.
   - Liberia and Peru: Exporter cleanest; Ship and Importer tied.
   - South Africa: Exporter noisiest; Ship and Importer tied (78%, just under the 80% line).
2. The Ship record is never ranked noisier than the Importer record. In Brazil and Australia it is ranked cleaner,
   and in those two countries it holds at all 16 lag pairs and under a second method (the Three cornered hat).
3. The stricter rule we fixed this week (non-overlapping intervals, plus a passing country twin, plus agreement with
   the hat) is not met anywhere. Brazil comes closest: its twin misses the ship Interval coverage bar by 2 points
   (78% against 80%). The size of each record's noise is still uncertain even where its rank is clear.
4. Replacing Gaussian white noise with noise fitted to our own data does not change what triple collocation can and
   cannot do. The same six scenarios fail clearly, and the point estimates stay within 25%.

## 1. What real noise looks like (Fitted noise *(v6)*)
Pair residuals *(v6)*: a Log ratio, 100 ln(x/y), minus its calendar-year mean. There are 15 country-pairs and
1,050 months in total.

| Property | Estimate | Meaning |
|---|---|---|
| Tail weight nu | 14.6 (excess kurtosis 0.54) | Close to Gaussian once Gross errors are flagged. Heavy tails were not the problem. |
| Persistence phi | -0.31 | Negative: a month that reads high is followed by one that reads low. This is the signature of tonnes counted in the neighbouring month (timing), not of a slow drift. About -0.09 of it comes from removing the yearly mean. |
| Volume exponent beta | 0.60 | Between constant (0) and proportional (1). Larger exporters have smaller relative noise, but less than in proportion. |

Formula used for every simulation from now on:

    noise_t = sigma * level_ref * (level_t / level_ref)^0.60 * eps_t
    eps_t   = -0.31 * eps_(t-1) + sqrt(1 - 0.31^2) * eta_t,   eta_t ~ Student-t(14.6), variance 1

Caveats:
- beta is fitted the same way as Ben's Expected dispersion for Q2 (ln dispersion on ln Exporter size, Higher SPI group),
  so it should be read together with Q2.
- Australia's ship/exporter pair has very low dispersion because both records cover the same two ports. That pulls
  the slope.

Figure: `fig_noise_shape.png`.

## 2. Scenario study repeated with Fitted noise (Report 2 item i)
Same 18 scenarios, planted values, seeds and bar (hash 711eb91). Only the noise shape changed.

|  | Holds | Narrow miss | Clear failure |
|---|---|---|---|
| Gaussian white noise (Report 2) | 5 | 7 | 6 |
| Fitted noise | 3 | 9 | 6 |

- The six clear failures are the same scenarios: A2 (clean ship record), D2 (50% Correlated error), E1 (false zero),
  E2 (unit slip), G1 and G2 (importer one or three months late).
- A1, A4 and H1 move down from holds to narrow miss, and J1 moves up from narrow miss to holds. Outside the six
  clear failures, bias stays within 25% and wrong calls stay at or below 3.2%.
- What changes is the Bootstrap interval: it runs slightly narrow (coverage 74% to 84%). We expected this, because a
  6-month block cannot fully carry negatively persistent noise.

Conclusion: Report 2's findings do not depend on the Gaussian assumption.

Figure: `fig_scenarios_fitted.png`.

## 3. Joint lag *(v6)* (Report 2 item iii)
The Joint lag picks the China and EU27 lags together, by the importer's YoY correlation with both the exporter and
the ship record.

| Country | Fitted lag (CHN, EU27) | Joint lag | Timing check CHN / EU27 |
|---|---|---|---|
| Australia | 1, 3 | 1, 3 | pass / fail |
| Brazil | 2, 3 | 2, 3 | pass / fail |
| Liberia | 3, 1 | 3, 1 | fail / pass |
| Peru | 1, 2 | 1, 0 | pass / pass (EU27 takes only 86 kt; its lag barely matters) |
| South Africa | 1, 0 | 1, 1 | pass / pass |

- Seven of ten lags now pass the Timing check, against five before. In three countries the Joint lag equals the
  Fitted lag, so their results are unchanged.
- South Africa is the one that moves:
  - exporter NSR 0.75 to 1.71
  - importer 1.58 to 1.04
  - ship 1.60 to 0.65
- Timing remains the largest single source of instability in our estimates.

TC at the Joint lag (NSR, 90% Bootstrap interval):

| Country | Exporter | Importer | Ship | Ship cleaner in x of 16 lag pairs |
|---|---|---|---|---|
| Australia | Negative variance (0-0.25) | 1.63 (1.34-2.62) | 0.54 (0.41-0.79) | 16 |
| Brazil | 1.25 (0.86-3.03) | 1.24 (0.94-2.54) | 0.20 (0-0.51) | 16 |
| Liberia | Negative variance (0-0.23) | 0.84 (0.68-1.09) | 0.84 (0.48-1.31) | 16 |
| Peru | Negative variance (0-1.01) | 3.29 (1.04-7.00) | 3.06 (1.51-5.53) | 16 |
| South Africa | 1.71 (0.93-4.58) | 1.04 (0.61-1.51) | 0.65 (0-1.25) | 8 |

Figures: `fig_tc_joint_lag.png`, `fig_lag_robustness.png`.

## 4. Real-table planted test (Report 2 item ii)
We planted extra noise of known size into one record of the real table at a time (500 draws) and checked that TC
charges it to that record.

- In four of five countries, TC charges planted noise to the right record:
  - median recovery 0.95 to 0.99, against a target of 1
  - leakage into the other two records at most 0.02
- Peru fails: 38% to 71% of the planted noise leaks into the exporter estimate. This is the weak link (importer-ship
  correlation 0.09) shown directly.
- Single draws range from about 0.4 to 1.6. With 57 to 59 rows, one sample can over- or understate a record's noise by
  half, which is why we report intervals.

Stage 2 as a flag detector (Ben's rules) is not run. That waits on the glossary question about Stage 2.

## 5. Three cornered hat *(v6)*: a second view
Each record's typical monthly miss in log points (about %), 2019 to 2024, with the 90% interval. The point estimates
are the same as the "second method" in Presentation 2 (slides 10 and 14); what is new is that it now lives in the
shared code, with intervals. Each year's mean is
removed, so a Coverage that shifts between years is not counted as noise. Timing differences are counted.

| Country | Exporter | Importer | Ship |
|---|---|---|---|
| Australia | 1.9 (0-3.3) | 7.3 (6.4-8.4) | 0.9 (0-1.8) |
| Brazil | 6.7 (5.1-8.8) | 10.2 (8.2-11.8) | 5.2 (2.6-6.5) |
| Liberia | 8.3 (0-14.3) | 29.6 (25.1-34.2) | 26.0 (18.8-32.9) |
| Peru | 15.3 (10.3-20.4) | 22.3 (17.4-25.4) | 22.0 (18.5-25.6) |
| South Africa | 11.4 (7.9-13.6) | 13.3 (10.3-14.5) | 10.4 (6.7-14.0) |

- The hat agrees with TC on the ship-versus-importer order in every country.
- Unlike TC, the hat measures the Exporter record in all five countries. Where TC returned a Negative variance
  (Australia, Liberia, Peru), the hat says the exporter is the cleanest or close to it, which supports Report 2's
  reading of "too clean to measure".
- The hat uses the same independence assumption as TC, so it is a second view, not an independent proof.

Figure: `fig_hat.png`.

## 6. Ranking with ties (rule from Presentation 2)
Share of 500 resamples, at the Joint lag, in which the first record is cleaner (lower NSR) than the second.
A Negative variance counts as zero noise. File: `results/final/tie_rule.csv`.

| Country | Ship cleaner than Importer | Exporter cleaner than Importer | Exporter cleaner than Ship | Ranking, cleanest first |
|---|---|---|---|---|
| Australia | 100% | 100% | 100% | Exporter, Ship, Importer |
| Brazil | 98% | 38% | 0% | Ship, then Exporter = Importer |
| Liberia | 61% | 100% | 100% | Exporter, then Ship = Importer |
| Peru | 34% | 82% | 84% | Exporter, then Ship = Importer |
| South Africa | 78% | 6% | 2% | Ship = Importer, then Exporter |

## 7. Country twins and the final verdict
A twin is the country's own smoothed Exporter record, used as the truth, plus Fitted noise sized by the hat.

| Country | Twin passes bar? | Ship vs Importer at the Joint lag | Verdict (rule in FINAL_BAR.md) | Exporter measurable by TC |
|---|---|---|---|---|
| Australia | No: ship coverage 78%, bias +54% | separated | not shown (twin fails; shared two-port scope) | No |
| Brazil | No: ship coverage 78% (narrow miss); wrong calls 1% | separated | not shown (twin narrowly misses) | Yes |
| Liberia | Yes | overlap | not shown | No |
| Peru | Yes | overlap; weak link | not shown | No |
| South Africa | Yes | overlap | not shown | Yes |

Twins are harder than reality. Smoothing the truth removes some real month-to-month movement, so Brazil's twin
ship NSR is 0.87, against 0.20 on the real table. A twin pass therefore means the method works even with more noise
than we observe.

## 8. Fourth record (Report 2 item iv): not run
No series in our table measures the same True flow. Splitting the Importer record into China and EU27 gives two
different scopes, which breaks the Measurement model. With n = 4 records there would be n(n-3)/2 = 2 spare equations
to test independence. A second ship-tracking provider for the same ports would be the natural fourth record (future
work).

## Limits to state in the presentation
- About 58 YoY rows per country: power to separate two records is low, and intervals are wide.
- Independence cannot be tested with three records. Correlated error between the two customs records would make
  them look cleaner (scenario D2 fails).
- Results move with the lag (South Africa) and with one bad month (Peru, Report 2).
- Fitted noise is one shape for all records and countries. sigma is the only per-record setting.
