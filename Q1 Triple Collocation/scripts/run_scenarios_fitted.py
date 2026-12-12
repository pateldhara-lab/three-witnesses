"""Scenario study repeated with the Fitted noise shape (FINAL_BAR.md, section B).

    python scripts/run_final.py                   # first: writes results/final/noise_shape.json
    python scripts/run_scenarios_fitted.py        # then this (a few minutes)

Same 18 scenarios, planted NSR values, seeds, bootstrap and bar (RECOVERY_BAR_scenarios.md, hash 711eb91) as
Report 2.  Only the noise changes: Student-t(nu) innovations, AR(1) persistence phi, volume exponent beta, all
fitted to the real Pair residuals.  Writes results/final/scenarios_fitted.csv and scenarios_fitted_report.txt,
and fig_scenarios_fitted.png (Gaussian vs Fitted noise, scenario by scenario).
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scenarios import build_scenarios, run_scenario, summarise, TOL
from fake_data import NAMES

N_RUNS, N_BOOT, BLOCK_LEN, LEVEL, SEED = 500, 500, 6, 0.90, 20261109     # identical to Report 2
OUT = os.path.join(ROOT, "results", "final")
sh = json.load(open(os.path.join(OUT, "noise_shape.json")))
shape = {"noise_nu": sh["nu"], "noise_phi": sh["phi"], "noise_beta": sh["beta"]}
gauss = pd.read_csv(os.path.join(ROOT, "results", "scenario_summary.csv")).set_index("scenario")

def verdict(s):
    if s["holds"]:
        return "holds"
    failed = [k for k, v in s["checks"].items() if not v]
    narrow = all(k.startswith("coverage") for k in failed) and min(s["coverage"][1:]) >= 0.75
    return "narrow miss" if narrow else "clear failure"

rows, L = [], ["SCENARIO STUDY WITH THE FITTED NOISE SHAPE (FINAL_BAR.md, B)",
               f"shape: nu {sh['nu']:.1f}, phi {sh['phi']:.2f}, beta {sh['beta']:.2f}; runs {N_RUNS}, bootstrap {N_BOOT}, "
               f"seed {SEED}+k; bar 711eb91 unchanged", "",
               f"{'scenario':<20}{'Gaussian (R2)':>15}{'Fitted noise':>15}   imp/ship median (planted)      coverage imp/ship  wrong call"]
for k, sc in enumerate(build_scenarios()):
    s = summarise(run_scenario(sc, N_RUNS, SEED + k, N_BOOT, BLOCK_LEN, LEVEL, shape=shape))
    g = gauss.loc[sc.name]
    gs = {"holds": bool(g.holds), "checks": {c: True for c in TOL}}
    gfail = [] if pd.isna(g.failed_checks) else str(g.failed_checks).split(";")
    gnarrow = (not g.holds) and all(f.startswith("coverage") for f in gfail) and min(g.importer_coverage, g.ships_coverage) >= 0.75
    gv = "holds" if g.holds else ("narrow miss" if gnarrow else "clear failure")
    v = verdict(s)
    p, m, c = s["planted"], s["median_est"], s["coverage"]
    rows.append({"scenario": sc.name, "gaussian_verdict": gv, "fitted_verdict": v, "holds": s["holds"],
                 "failed_checks": ";".join(x for x, ok in s["checks"].items() if not ok),
                 **{f"{n}_planted": p[i] for i, n in enumerate(NAMES)},
                 **{f"{n}_median_est": m[i] for i, n in enumerate(NAMES)},
                 **{f"{n}_coverage": c[i] for i, n in enumerate(NAMES)},
                 "right_call": s["right_call"], "wrong_call": s["wrong_call"], "failed_run_share": s["flag_share"]})
    L.append(f"{sc.name:<20}{gv:>15}{v:>15}   {m[1]:.2f}/{m[2]:.2f} ({p[1]:.2f}/{p[2]:.2f}){'':>8}{c[1]:>6.0%}/{c[2]:<6.0%}{s['wrong_call']:>9.1%}")
    print(L[-1], flush=True)
t = pd.DataFrame(rows); t.to_csv(os.path.join(OUT, "scenarios_fitted.csv"), index=False)
cnt = lambda col: {x: int((t[col] == x).sum()) for x in ("holds", "narrow miss", "clear failure")}
L += ["", f"Gaussian (Report 2): {cnt('gaussian_verdict')}", f"Fitted noise:        {cnt('fitted_verdict')}"]
open(os.path.join(OUT, "scenarios_fitted_report.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L[-2:]))

order = {"holds": 2, "narrow miss": 1, "clear failure": 0}
cols = {"holds": "#00b894", "narrow miss": "#f2a600", "clear failure": "#ec4647"}
fig, ax = plt.subplots(figsize=(10, 3.2))
for i, r in t.iterrows():
    for j, col in enumerate(("gaussian_verdict", "fitted_verdict")):
        ax.add_patch(plt.Rectangle((i - 0.45, 1 - j - 0.42), 0.9, 0.84, color=cols[r[col]], lw=0))
ax.set_xlim(-0.6, len(t) - 0.4); ax.set_ylim(-0.6, 1.6)
ax.set_yticks([1, 0]); ax.set_yticklabels(["Gaussian white\nnoise (Report 2)", "Fitted noise"])
ax.set_xticks(range(len(t))); ax.set_xticklabels([s.split("_")[0] for s in t.scenario], fontsize=9)
for s in ax.spines.values(): s.set_visible(False)
ax.tick_params(length=0); ax.grid(False)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=cols[k], label=k.capitalize()) for k in cols],
          loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig_scenarios_fitted.png"), dpi=200)
print("Saved results/final/scenarios_fitted.*")
