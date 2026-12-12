"""Final Q1 analyses (FINAL_BAR.md, sections A, C, D, E, F).  Section B is scripts/run_scenarios_fitted.py.

    python scripts/run_final.py              # full run (a few minutes)
    python scripts/run_final.py --quick      # 40 runs / 100 resamples, to check it works

Reads data/side_by_side.csv and ../Processed/lag_table.csv.  Writes results/final/:
    noise_shape.json             Fitted noise shape (nu, phi, beta)                 [A]
    pair_residual_summary.csv    sd, tails and persistence of every Pair residual    [A]
    hat.csv                      Three cornered hat by country and record            [F]
    joint_lag.csv, lag_grid.csv  Joint lag choice and all 16 lag pairs                [D]
    tc_joint_lag.csv             TC at the Joint lag with Bootstrap intervals          [D]
    planted_test.csv             Real-table planted test                              [E]
    twins.csv                    Country twins against the scenario bar               [C]
    tie_rule.csv                 Ranking with ties (rule from Presentation 2)
    verdict.csv                  Final verdict per country (rule in FINAL_BAR.md)
    final_report.txt             Everything above in words
    fig_*.png                    Figures for the slides
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

from table_io import load_table, country_yoy, TC_NAMES
from triple_collocation import triple_collocation
from study import bootstrap_ranges, block_bootstrap_indices, cov_batch, tc_batch
import noise_fit as nf
import joint_lag as jl
import real_table_test as rt
import twins as tw

ap = argparse.ArgumentParser()
ap.add_argument("--table", default=os.path.join(ROOT, "data", "side_by_side.csv"))
ap.add_argument("--lag-table", default=os.path.join(ROOT, "..", "Processed", "lag_table.csv"))
ap.add_argument("--quick", action="store_true")
a = ap.parse_args()

SEED = 20261208
N_BOOT, N_TWIN, N_DRAW = (100, 40, 100) if a.quick else (500, 500, 500)
COUNTRIES = ["AUS", "BRA", "LBR", "PER", "ZAF"]
NAMES = {"AUS": "Australia", "BRA": "Brazil", "LBR": "Liberia", "PER": "Peru", "ZAF": "South Africa"}
REC_LABEL = {"exporter": "Exporter record", "importer": "Importer record", "ships": "Ship record"}
COL = {"exporter": "#257de0", "importer": "#f47230", "ships": "#00b894"}   # categorical slots 1-3
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
OUT = os.path.join(ROOT, "results", "final")
os.makedirs(OUT, exist_ok=True)
try:
    GIT = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                         text=True, check=True).stdout.strip()
except Exception:
    GIT = "not a git repo"

plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})

df = load_table(a.table)
lagtab = pd.read_csv(a.lag_table)
L = ["=" * 78, "FINAL Q1 ANALYSES (FINAL_BAR.md)", "=" * 78,
     f"table: {os.path.basename(a.table)}   code version (git): {GIT}   seed {SEED}   "
     f"{'QUICK RUN - not for reporting' if a.quick else 'full run'}",
     f"bootstrap {N_BOOT} resamples x 6-month blocks; twins {N_TWIN} datasets; planted test {N_DRAW} draws", ""]
fmt = lambda v, d=2: "undefined" if not np.isfinite(v) else f"{v:.{d}f}"

# ======================================================================= A. Pair residuals, Fitted noise
levels = {c: nf.window_levels(df, c) for c in COUNTRIES}
resid = {c: nf.pair_residuals(levels[c]) for c in COUNTRIES}
shape = nf.fit_noise_shape(resid, levels)
json.dump({k: v for k, v in shape.items() if k != "phi_by_pair"}, open(os.path.join(OUT, "noise_shape.json"), "w"),
          indent=2)
rows = []
for c in COUNTRIES:
    for p in nf.PAIR_NAMES:
        s = resid[c][p].dropna()
        rows.append({"country": c, "pair": p, "months": len(s), "sd_log_points": s.std(ddof=1),
                     "excess_kurtosis": stats.kurtosis(s, fisher=True), "lag1_autocorr": shape["phi_by_pair"][(c, p)],
                     "largest_abs": s.abs().max()})
prs = pd.DataFrame(rows)
prs.to_csv(os.path.join(OUT, "pair_residual_summary.csv"), index=False)
L += ["A. PAIR RESIDUALS AND THE FITTED NOISE",
      "   Pair residual = Log ratio 100 ln(x/y) minus its calendar-year mean; sd in log points (about %).",
      f"   {'country':<8}" + "".join(f"{p:>10}" for p in nf.PAIR_NAMES) + "   (sd, log points)"]
for c in COUNTRIES:
    L.append(f"   {c:<8}" + "".join(f"{prs[(prs.country == c) & (prs.pair == p)].sd_log_points.iloc[0]:>10.1f}"
                                      for p in nf.PAIR_NAMES))
L += ["   Fitted noise shape (one for all records):",
      f"     tail weight nu   = {shape['nu']:.1f}   (Student-t fit to {shape['n_resid']} standardised residuals; "
      f"excess kurtosis {shape['excess_kurtosis']:.2f}; Gaussian = infinite nu, 0 kurtosis)",
      f"     persistence phi  = {shape['phi']:.2f}   (median lag-1 autocorrelation over 15 country-pairs; "
      "within-year demeaning alone pulls it down by about 0.09)",
      f"     volume exponent  = {shape['beta']:.2f}   (1 + slope {shape['slope_lns_on_lnF']:.2f}, se "
      f"{shape['slope_se']:.2f} not adjusted for clustering, {shape['n_country_years']} country-year-pairs, Higher SPI group)",
      "     -> noise_t = sigma * level_ref * (level_t/level_ref)^beta * eps_t,  eps_t = phi eps_(t-1) + "
      "sqrt(1-phi^2) eta_t,  eta ~ t(nu) with variance 1", ""]

# ======================================================================= F. Three cornered hat
rng = np.random.default_rng(SEED + 5)
hat_rows = []
L += ["F. THREE CORNERED HAT: each record's typical monthly miss, log points (about %), 90% interval",
      f"   {'country':<14}{'months':>7}{'Exporter':>22}{'Importer':>22}{'Ship':>22}"]
for c in COUNTRIES:
    u = resid[c].to_numpy()
    k, n = resid[c].index.year.nunique(), len(u)
    f = n / (n - k)                                                    # degrees of freedom of within-year means
    h = nf.hat_from_residuals(u) * f
    lo, hi, neg = nf.hat_bootstrap(u, N_BOOT, 6, rng)
    lo, hi = lo * np.sqrt(f), hi * np.sqrt(f)
    cells = []
    for i, r in enumerate(TC_NAMES):
        sd = np.sqrt(h[i]) if h[i] >= 0 else np.nan
        hat_rows.append({"country": c, "record": r, "months": n, "noise_var_logpt2": h[i], "sd_log_points": sd,
                         "lo": lo[i], "hi": hi[i], "negative_share": neg[i]})
        cells.append(f"{fmt(sd, 1)} ({lo[i]:.1f}-{hi[i]:.1f})")
    L.append(f"   {NAMES[c]:<14}{n:>7}" + "".join(f"{x:>22}" for x in cells))
hat = pd.DataFrame(hat_rows)
hat.to_csv(os.path.join(OUT, "hat.csv"), index=False)
L += ["   Removes each year's mean, so a Coverage that changes between years does not count as noise.",
      "   Timing differences between records count as noise here.", ""]

# ======================================================================= D. Joint lag and TC
grids, jrows, joint = [], [], {}
for c in COUNTRIES:
    g = jl.lag_grid(df, c)
    grids.append(g)
    lc, le = jl.choose_joint_lag(g)
    joint[c] = (lc, le)
    fl = df[df.country == c][["lag_china", "lag_eu"]].iloc[0].astype(int)
    for imp, lag, flag in (("CHN", lc, int(fl.lag_china)), ("EU27", le, int(fl.lag_eu))):
        lt = lagtab[(lagtab.country == c) & (lagtab.importer == imp)].iloc[0]
        jrows.append({"country": c, "importer": imp, "fitted_lag": flag, "joint_lag": lag,
                      "sailing_low": int(lt.start_low_months), "sailing_high": int(lt.start_high_months),
                      "timing_fitted": jl.timing_check(flag, lt.start_low_months, lt.start_high_months),
                      "timing_joint": jl.timing_check(lag, lt.start_low_months, lt.start_high_months),
                      "joint_score_fitted": float(g[(g.lag_china == fl.lag_china) & (g.lag_eu == fl.lag_eu)].joint_score.iloc[0]),
                      "joint_score_joint": float(g.joint_score.max())})
grid = pd.concat(grids, ignore_index=True)
grid.to_csv(os.path.join(OUT, "lag_grid.csv"), index=False)
jt = pd.DataFrame(jrows)
jt.to_csv(os.path.join(OUT, "joint_lag.csv"), index=False)
dfj = jl.table_with_lags(df, joint)

rng = np.random.default_rng(SEED + 3)
tc_rows, yoy_joint = [], {}
for c in COUNTRIES:
    ci = country_yoy(dfj, c)
    yoy_joint[c] = ci.yoy
    res = triple_collocation(ci.yoy, TC_NAMES)
    lo, hi, sneg, _ = bootstrap_ranges(ci.yoy, N_BOOT, 6, rng)
    corr = np.corrcoef(ci.yoy.T)
    row = {"country": c, "rows": ci.n_yoy_rows, "lag_china": joint[c][0], "lag_eu": joint[c][1],
           "status": "ok" if res.ok else "failed", "reasons": ";".join(res.reasons),
           "link_min_corr": min(corr[0, 1], corr[0, 2], corr[1, 2])}
    for i, r in enumerate(TC_NAMES):
        row[r] = res.rel_noise[i]; row[r + "_lo"] = lo[i]; row[r + "_hi"] = hi[i]
        row[r + "_negative_share"] = sneg[i]
    tc_rows.append(row)
tcj = pd.DataFrame(tc_rows)
tcj.to_csv(os.path.join(OUT, "tc_joint_lag.csv"), index=False)

# robustness over all 16 lag pairs: is the ship record estimated cleaner than the importer record?
rob = []
for c in COUNTRIES:
    for lc in jl.LAGS:
        for le in jl.LAGS:
            yo = country_yoy(jl.table_with_lags(df, {c: (lc, le)}), c).yoy
            C = np.cov(yo, rowvar=False)
            nv, sv = tc_batch(C[None])
            nv, sv = nv[0], sv[0]
            rel = np.where((sv > 0), np.sqrt(np.clip(nv, 0, None) / np.where(sv > 0, sv, np.nan)), np.nan)
            rob.append({"country": c, "lag_china": lc, "lag_eu": le, "importer_nsr": rel[1], "ships_nsr": rel[2],
                        "ships_cleaner": bool(nv[2] / max(sv[2], 1e-12) < nv[1] / max(sv[1], 1e-12))})
rob = pd.DataFrame(rob)
rob.to_csv(os.path.join(OUT, "lag_robustness.csv"), index=False)

L += ["D. JOINT LAG AND TC ON THE REAL TABLE",
      "   Joint lag = (China, EU27) pair maximising mean YoY corr of the importer with BOTH the exporter and ship records.",
      f"   {'country':<14}{'Fitted lag':>12}{'Joint lag':>11}{'Timing (CHN/EU) fitted -> joint':>34}"]
for c in COUNTRIES:
    r = jt[jt.country == c]
    fit = f"{int(r.fitted_lag.iloc[0])},{int(r.fitted_lag.iloc[1])}"
    jo = f"{int(r.joint_lag.iloc[0])},{int(r.joint_lag.iloc[1])}"
    yn = lambda b: "pass" if b else "fail"
    tim = f"{yn(r.timing_fitted.iloc[0])}/{yn(r.timing_fitted.iloc[1])} -> {yn(r.timing_joint.iloc[0])}/{yn(r.timing_joint.iloc[1])}"
    L.append(f"   {NAMES[c]:<14}{fit:>12}{jo:>11}{tim:>34}")
L += ["", "   NSR at the Joint lag (lower = cleaner), 90% Bootstrap interval, share of resamples with a Negative variance",
      f"   {'country':<14}{'rows':>5}{'Exporter':>26}{'Importer':>26}{'Ship':>26}   ships cleaner in x/16 lag pairs"]
for _, r in tcj.iterrows():
    cells = [f"{fmt(r[n])} ({r[n + '_lo']:.2f}-{r[n + '_hi']:.2f}; {r[n + '_negative_share']:.0%})" for n in TC_NAMES]
    k = int(rob[rob.country == r.country].ships_cleaner.sum())
    L.append(f"   {NAMES[r.country]:<14}{int(r.rows):>5}" + "".join(f"{x:>26}" for x in cells) + f"   {k:>6}/16")
    if r.reasons:
        L.append(f"   {'':<19}status: {r.reasons}")
L.append("")

# ======================================================================= Tie rule (promised in Presentation 2)
# "Rank only if the order holds in 80% of resamples; otherwise say tied" (Presentation 2, Q1 road ahead, step 5).
# A Negative variance counts as zero noise (too clean to measure), so that record ranks as cleanest in that resample.
rng = np.random.default_rng(SEED + 6)
SHORT = {"exporter": "Exporter", "importer": "Importer", "ships": "Ship"}
tie_rows = []
L += ["TIE RULE (Presentation 2): rank two records only if one is cleaner in at least 80% of resamples, else 'tied'",
      f"   {'country':<14}{'Ship<Imp':>10}{'Exp<Imp':>10}{'Exp<Ship':>10}   ranking at the Joint lag (cleanest first)"]
for c in COUNTRIES:
    y = yoy_joint[c]
    idx = block_bootstrap_indices(len(y), 6, N_BOOT, rng)
    nv, sv = tc_batch(cov_batch(y[idx]))
    ratio = np.clip(nv, 0, None) / np.where(sv > 0, sv, np.nan)
    pairs = {("ships", "importer"): (2, 1), ("exporter", "importer"): (0, 1), ("exporter", "ships"): (0, 2)}
    share = {k: float(np.nanmean(ratio[:, i] < ratio[:, j])) for k, (i, j) in pairs.items()}
    words = []
    for (a1, b1), v in share.items():
        if v >= 0.8:
            words.append(f"{SHORT[a1]} cleaner than {SHORT[b1]}")
        elif v <= 0.2:
            words.append(f"{SHORT[b1]} cleaner than {SHORT[a1]}")
        else:
            words.append(f"{SHORT[a1]} and {SHORT[b1]} tied")
    tie_rows.append({"country": c, "share_ships_cleaner_than_importer": share[("ships", "importer")],
                     "share_exporter_cleaner_than_importer": share[("exporter", "importer")],
                     "share_exporter_cleaner_than_ships": share[("exporter", "ships")], "ranking": "; ".join(words)})
    L.append(f"   {NAMES[c]:<14}{share[('ships', 'importer')]:>10.0%}{share[('exporter', 'importer')]:>10.0%}"
             f"{share[('exporter', 'ships')]:>10.0%}   " + "; ".join(words))
pd.DataFrame(tie_rows).to_csv(os.path.join(OUT, "tie_rule.csv"), index=False)
L.append("")

# ======================================================================= E. Real-table planted test
rng = np.random.default_rng(SEED + 4)
prow = []
L += ["E. REAL-TABLE PLANTED TEST (extra noise of known variance planted in one record, 500 draws)",
      "   recovery = rise in that record's estimated Noise variance / planted variance (target 1); leak = same for the others (target 0)",
      f"   {'country':<14}{'record':<10}{'recovery median (5-95%)':>26}{'rises in':>10}{'leak median (others)':>24}  holds"]
for c in COUNTRIES:
    for i, r in enumerate(TC_NAMES):
        out = rt.run_planted(yoy_joint[c], i, N_DRAW, rng)
        ok = rt.holds(out)
        prow.append({"country": c, "record": r, "added_var": out["added_var"], "recovery_median": out["recovery_median"],
                     "recovery_p05": out["recovery_p05"], "recovery_p95": out["recovery_p95"],
                     "share_estimate_rises": out["share_estimate_rises"],
                     "leak_median_1": out["leak_median"][0], "leak_median_2": out["leak_median"][1], "holds": ok})
        L.append(f"   {NAMES[c]:<14}{r:<10}{out['recovery_median']:>8.2f} ({out['recovery_p05']:.2f} to {out['recovery_p95']:.2f})"
                 f"{out['share_estimate_rises']:>10.0%}{out['leak_median'][0]:>12.2f}{out['leak_median'][1]:>8.2f}    {'yes' if ok else 'NO'}")
pt = pd.DataFrame(prow)
pt.to_csv(os.path.join(OUT, "planted_test.csv"), index=False)
L.append("")

# ======================================================================= C. Country twins
twin_rows = []
L += ["C. COUNTRY TWINS (real-shaped truth + Fitted noise with each country's hat sigmas), scenario bar 711eb91",
      f"   {'country':<14}{'realised NSR E/M/S':>22}{'estimated E/M/S':>22}{'coverage M/S':>14}{'bias M/S':>14}"
      f"{'right/wrong call':>18}  holds"]
for k, c in enumerate(COUNTRIES):
    lv = levels[c]
    truth = tw.twin_truth(lv["E"])
    both = lv.dropna()
    scales = [1.0, both["M"].sum() / both["E"].sum(), both["S"].sum() / both["E"].sum()]
    sig = [hat[(hat.country == c) & (hat.record == r)].sd_log_points.iloc[0] for r in TC_NAMES]
    sig = [s if np.isfinite(s) else 0.0 for s in sig]
    rng = np.random.default_rng(SEED + 2 + 100 * (k + 1))
    out = tw.run_twin(truth, scales, sig, {"nu": shape["nu"], "phi": shape["phi"], "beta": shape["beta"]},
                      N_TWIN, N_BOOT, rng)
    s = tw.score_twin(out)
    real_tc = tcj[tcj.country == c].iloc[0]
    twin_rows.append({"country": c, "sigma_E": sig[0], "sigma_M": sig[1], "sigma_S": sig[2],
                      **{f"realised_{r}": s["median_realised"][i] for i, r in enumerate(TC_NAMES)},
                      **{f"estimated_{r}": s["median_est"][i] for i, r in enumerate(TC_NAMES)},
                      **{f"coverage_{r}": s["coverage"][i] for i, r in enumerate(TC_NAMES)},
                      **{f"bias_{r}": s["bias"][i] for i, r in enumerate(TC_NAMES)},
                      **{f"undefined_{r}": s["undefined"][i] for i, r in enumerate(TC_NAMES)},
                      **{f"real_tc_{r}": real_tc[r] for r in TC_NAMES},
                      "right_call": s["right_call"], "wrong_call": s["wrong_call"],
                      "failed_run_share": s["failed_run_share"], "holds": s["holds"],
                      "failed_checks": ";".join(k2 for k2, v in s["checks"].items() if not v)})
    mr, me = s["median_realised"], s["median_est"]
    L.append(f"   {NAMES[c]:<14}{mr[0]:>8.2f}{mr[1]:>7.2f}{mr[2]:>7.2f}{me[0]:>8.2f}{me[1]:>7.2f}{me[2]:>7.2f}"
             f"{s['coverage'][1]:>8.0%}{s['coverage'][2]:>6.0%}{s['bias'][1]:>8.0%}{s['bias'][2]:>6.0%}"
             f"{s['right_call']:>10.0%}/{s['wrong_call']:<6.0%}  {'yes' if s['holds'] else 'NO: ' + twin_rows[-1]['failed_checks']}")
twins = pd.DataFrame(twin_rows)
twins.to_csv(os.path.join(OUT, "twins.csv"), index=False)
L.append("   Real TC at the Joint lag, for comparison (E/M/S): " + "; ".join(
    f"{c} {fmt(tcj[tcj.country == c].exporter.iloc[0])}/{fmt(tcj[tcj.country == c].importer.iloc[0])}/"
    f"{fmt(tcj[tcj.country == c].ships.iloc[0])}" for c in COUNTRIES))
L.append("")

# ======================================================================= Verdict (rule fixed in FINAL_BAR.md)
vrows = []
L += ["VERDICT PER COUNTRY (rule in FINAL_BAR.md)"]
for c in COUNTRIES:
    r = tcj[tcj.country == c].iloc[0]
    tws = twins[twins.country == c].iloc[0]
    hS = hat[(hat.country == c) & (hat.record == "ships")].noise_var_logpt2.iloc[0]
    hM = hat[(hat.country == c) & (hat.record == "importer")].noise_var_logpt2.iloc[0]
    sep_better = r.ships_hi < r.importer_lo
    sep_worse = r.ships_lo > r.importer_hi
    why = []
    if sep_better or sep_worse:
        if not tws.holds:
            why.append("twin fails (" + tws.failed_checks + ")")
        if sep_better and not hS < hM:
            why.append("hat ranks them the other way")
        if sep_worse and not hS > hM:
            why.append("hat ranks them the other way")
    else:
        why.append("ship and importer intervals overlap at the Joint lag")
    if not why:
        verdict = "Ship record cleaner than Importer record: shown" if sep_better else "Ship record noisier than Importer record: shown"
    else:
        verdict = "Ship vs Importer: not shown"
    exp_meas = r.exporter_negative_share <= 0.20
    vrows.append({"country": c, "verdict": verdict, "reason": "; ".join(why),
                  "exporter_measurable": exp_meas, "exporter_negative_share": r.exporter_negative_share})
    L.append(f"   {NAMES[c]:<14}{verdict}" + (f"  [{'; '.join(why)}]" if why else "") +
             f"   | Exporter record {'measurable' if exp_meas else 'not measurable'} "
             f"(Negative variance in {r.exporter_negative_share:.0%} of resamples)")
pd.DataFrame(vrows).to_csv(os.path.join(OUT, "verdict.csv"), index=False)
open(os.path.join(OUT, "final_report.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))

# ======================================================================= Figures
def legend_handles():
    return [plt.Line2D([], [], marker="o", ls="", color=COL[r], label=REC_LABEL[r], markersize=7) for r in TC_NAMES]

# 1. NSR at the Joint lag
fig, axs = plt.subplots(1, 5, figsize=(11, 3.8), sharey=True)
for ax, c in zip(axs, COUNTRIES):
    r = tcj[tcj.country == c].iloc[0]
    ax.axhline(1, color=INK2, lw=0.8, ls="--")
    for i, n in enumerate(TC_NAMES):
        ax.vlines(i, r[n + "_lo"], min(r[n + "_hi"], 6.9), color=COL[n], lw=2.5)
        if np.isfinite(r[n]):
            ax.plot(i, r[n], "o", color=COL[n], ms=8, mec="white", mew=2)
        else:
            ax.plot(i, 0, "o", mfc="white", mec=COL[n], ms=8, mew=2)
    ax.set_xticks(range(3)); ax.set_xticklabels(["Exp.", "Imp.", "Ship"])
    ax.set_title(NAMES[c], fontsize=10, color=INK); ax.set_xlim(-0.6, 2.6); ax.grid(axis="x", visible=False)
axs[0].set_ylabel("Noise-to-signal ratio (NSR)"); axs[0].set_ylim(-0.15, 7)
fig.legend(handles=legend_handles(), loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.05))
fig.text(0.01, 0.01, "Dots: estimate. Bars: 90% Bootstrap interval. Open dot: Negative variance. Dashed: noise = signal.",
         fontsize=8, color=INK2)
plt.tight_layout(rect=(0, 0.15, 1, 1)); plt.savefig(os.path.join(OUT, "fig_tc_joint_lag.png"), dpi=200); plt.close()

# 2. Three cornered hat
fig, axs = plt.subplots(1, 5, figsize=(11, 3.8), sharey=True)
for ax, c in zip(axs, COUNTRIES):
    for i, n in enumerate(TC_NAMES):
        r = hat[(hat.country == c) & (hat.record == n)].iloc[0]
        ax.vlines(i, r.lo, r.hi, color=COL[n], lw=2.5)
        if np.isfinite(r.sd_log_points):
            ax.plot(i, r.sd_log_points, "o", color=COL[n], ms=8, mec="white", mew=2)
        else:
            ax.plot(i, 0, "o", mfc="white", mec=COL[n], ms=8, mew=2)
    ax.set_xticks(range(3)); ax.set_xticklabels(["Exp.", "Imp.", "Ship"])
    ax.set_title(NAMES[c], fontsize=10, color=INK); ax.set_xlim(-0.6, 2.6); ax.grid(axis="x", visible=False)
axs[0].set_ylabel("Typical monthly miss (log points, about %)")
fig.legend(handles=legend_handles(), loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.05))
fig.text(0.01, 0.01, "Three cornered hat on Pair residuals, 2019-2024. Bars: 90% Bootstrap interval.", fontsize=8, color=INK2)
plt.tight_layout(rect=(0, 0.15, 1, 1)); plt.savefig(os.path.join(OUT, "fig_hat.png"), dpi=200); plt.close()

# 3. Noise shape: residual distribution vs Gaussian and t; dispersion vs size
z = np.concatenate([(resid[c][p].dropna() / resid[c][p].dropna().std(ddof=1)).to_numpy()
                    for c in COUNTRIES for p in nf.PAIR_NAMES])
fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
ax = axs[0]
ax.hist(z, bins=np.linspace(-5, 5, 41), density=True, color="#c9ddf6", edgecolor="white", lw=1)
xx = np.linspace(-5, 5, 300)
ax.plot(xx, stats.norm.pdf(xx), color=INK2, lw=2, ls="--", label="Gaussian")
ax.plot(xx, stats.t.pdf(xx, shape["nu"], scale=shape["t_scale"]), color=COL["exporter"], lw=2,
        label=f"Student-t, nu = {shape['nu']:.0f}")
ax.set_yscale("log"); ax.set_ylim(1e-3, 1); ax.set_xlabel("Pair residual / its sd"); ax.set_ylabel("Density (log scale)")
ax.legend(frameon=False); ax.set_title("Tails: close to Gaussian once Gross errors are removed", fontsize=10, color=INK)
ax = axs[1]
for c in COUNTRIES:
    F = nf.exporter_size(levels[c])
    for p in nf.PAIR_NAMES:
        s = nf.annual_dispersion(resid[c][p])
        yy = [y for y in s.index if y in F.index]
        ax.plot(F[yy], s[yy], "o", color=COL["importer"] if c == "LBR" else COL["exporter"], ms=5, alpha=0.75,
                mec="white", mew=0.8)
ax.set_xscale("log"); ax.set_yscale("log")
for axis in (ax.xaxis, ax.yaxis):
    axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    axis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.set_xticks([0.3, 1, 3, 10, 30]); ax.set_yticks([2, 5, 10, 20, 40])
ax.set_xlabel("Exporter size (Mt per month, log)"); ax.set_ylabel("Annual dispersion of Pair residual (log points)")
ax.set_title(f"Volume: beta = {shape['beta']:.2f} (1 = proportional)", fontsize=10, color=INK)
ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", color=COL["exporter"], label="Higher SPI group (used in fit)"),
                   plt.Line2D([], [], marker="o", ls="", color=COL["importer"], label="Liberia (not used)")], frameon=False)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig_noise_shape.png"), dpi=200); plt.close()

# 4. Lag robustness heat table: share of lag pairs with ships cleaner
fig, axs = plt.subplots(1, 5, figsize=(11, 2.8))
for ax, c in zip(axs, COUNTRIES):
    m = rob[rob.country == c].pivot(index="lag_china", columns="lag_eu", values="ships_cleaner").astype(float)
    ax.imshow(m.to_numpy(), cmap=matplotlib.colors.ListedColormap(["#f9d3be", "#9fe3d2"]), vmin=0, vmax=1)
    lc, le = joint[c]
    ax.add_patch(plt.Rectangle((le - 0.5, lc - 0.5), 1, 1, fill=False, ec=INK, lw=2))
    for (i, j), v in np.ndenumerate(m.to_numpy()):
        ax.text(j, i, "S" if v else "I", ha="center", va="center", fontsize=8, color=INK)
    ax.set_xticks(range(4)); ax.set_yticks(range(4)); ax.grid(False)
    ax.set_xlabel("EU27 lag"); ax.set_title(NAMES[c], fontsize=10, color=INK)
axs[0].set_ylabel("China lag")
fig.text(0.01, 0.01, "S: Ship record estimated cleaner than Importer record at that lag pair. I: Importer cleaner. "
         "Box: Joint lag.", fontsize=8, color=INK2)
plt.tight_layout(rect=(0, 0.06, 1, 1)); plt.savefig(os.path.join(OUT, "fig_lag_robustness.png"), dpi=200); plt.close()
print(f"\nSaved to {os.path.relpath(OUT)}")
