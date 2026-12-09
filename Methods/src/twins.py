"""Country twins (FINAL_BAR.md, section C).

A twin is a simulated version of one exporter that keeps its real shape and its measured noise:
    truth_t   = the country's Exporter record smoothed by a centred 3-month mean (Mt)
    record_i  = scale_i * truth_t + Fitted noise_i
    Fitted noise_i,t = (sigma_i / 100) * scale_i * level_ref * (truth_t / level_ref)^beta * eps_i,t
with sigma_i the record's Three cornered hat estimate (log points), scale_i its Coverage relative to the exporter,
and eps the Fitted noise shape (Student-t(nu) innovations, AR(1) persistence phi, unit variance).

Each dataset's planted value is its realised NSR on the YoY difference series (sd of YoY noise / sd of YoY signal),
because with a real-shaped truth the NSR is a result of sigma, not a number set in advance.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from fake_data import shaped_unit_noise
from triple_collocation import triple_collocation, yoy_changes
from study import bootstrap_ranges

NAMES = ("exporter", "importer", "ships")
SIGMA_FLOOR = 1.0     # log points: used when the hat says "too clean to measure"


def twin_truth(exporter_levels: pd.Series) -> np.ndarray:
    """Centred 3-month mean of the Exporter record, gaps filled by linear interpolation (tonnes)."""
    s = exporter_levels.astype(float).interpolate(limit_direction="both")
    return s.rolling(3, center=True, min_periods=1).mean().to_numpy()


def simulate_twin(truth: np.ndarray, scales, sigmas, shape: dict, rng):
    n = len(truth)
    ref = truth.mean()
    eps = shaped_unit_noise(n, 3, shape.get("nu"), shape.get("phi", 0.0), rng)
    m = (truth / ref) ** shape.get("beta", 0.0)
    a = np.asarray(scales, float)
    sig = np.maximum(np.asarray(sigmas, float), SIGMA_FLOOR) / 100.0
    noise = eps * (m[:, None] * sig * a * ref)
    rec = a * truth[:, None] + noise
    dy, dn, dt = yoy_changes(rec), yoy_changes(noise), yoy_changes(truth)
    realised = dn.std(axis=0, ddof=1) / (a * dt.std(ddof=1))
    return dy, realised


def run_twin(truth, scales, sigmas, shape, n_runs: int, n_boot: int, rng, block_len: int = 6):
    R = n_runs
    out = {"rel": np.full((R, 3), np.nan), "nv": np.full((R, 3), np.nan), "lo": np.full((R, 3), np.nan),
           "hi": np.full((R, 3), np.nan), "real": np.full((R, 3), np.nan), "failed_run": np.zeros(R, bool)}
    for r in range(R):
        dy, realised = simulate_twin(truth, scales, sigmas, shape, rng)
        res = triple_collocation(dy, NAMES)
        lo, hi, _, _ = bootstrap_ranges(dy, n_boot, block_len, rng)
        out["rel"][r], out["nv"][r], out["lo"][r], out["hi"][r] = res.rel_noise, res.noise_var, lo, hi
        out["real"][r] = realised
        out["failed_run"][r] = not res.ok
    return out


def score_twin(out, tol=None) -> dict:
    """Same three checks as the scenario bar (711eb91), against each dataset's realised NSR."""
    tol = tol or {"coverage_min": 0.80, "bias_max": 0.25, "wrong_call_max": 0.05}
    lo, hi, rel, real = out["lo"], out["hi"], out["rel"], out["real"]
    cover = np.array([np.mean((lo[:, i] <= real[:, i]) & (real[:, i] <= hi[:, i])) for i in range(3)])
    med_est = np.array([np.nanmedian(rel[:, i]) for i in range(3)])
    med_real = np.median(real, axis=0)
    bias = med_est / med_real - 1
    with np.errstate(invalid="ignore"):
        ships_worse_call = (lo[:, 2] > hi[:, 1])
        ships_better_call = (hi[:, 2] < lo[:, 1])
    truly_worse = real[:, 2] > real[:, 1]
    wrong = np.where(truly_worse, ships_better_call, ships_worse_call)
    right = np.where(truly_worse, ships_worse_call, ships_better_call)
    checks = {"coverage_importer": cover[1] >= tol["coverage_min"], "coverage_ships": cover[2] >= tol["coverage_min"],
              "bias_importer": abs(bias[1]) <= tol["bias_max"], "bias_ships": abs(bias[2]) <= tol["bias_max"],
              "wrong_call": float(np.mean(wrong)) <= tol["wrong_call_max"]}
    return {"coverage": cover, "median_est": med_est, "median_realised": med_real, "bias": bias,
            "undefined": 1 - np.isfinite(rel).mean(axis=0), "failed_run_share": float(out["failed_run"].mean()),
            "right_call": float(np.mean(right)), "wrong_call": float(np.mean(wrong)),
            "checks": {k: bool(v) for k, v in checks.items()}, "holds": bool(all(checks.values()))}
