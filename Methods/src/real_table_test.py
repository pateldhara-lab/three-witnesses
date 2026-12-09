"""Real-table planted test (FINAL_BAR.md, section E).

Plant independent noise of known variance into ONE record of the real YoY difference table and check that triple
collocation charges the extra variance to that record, and not to the other two.

    recovery = (new estimated Noise variance - old) / added variance        target 1
    leakage  = change in each other record's estimated Noise variance / added variance   target 0

This uses the real covariance structure and the real number of rows (57 to 59), so it shows what TC can and cannot
see on our own data, without needing to know the True flow.
"""
from __future__ import annotations

import numpy as np

from study import cov_batch, tc_batch


def planted_variance(noise_var: float, total_var: float, min_share: float = 0.05) -> float:
    """Variance to add: the record's own Noise variance (doubling it); if that is negative or below
    min_share of the total, half the record's total YoY variance."""
    return float(noise_var) if noise_var >= min_share * total_var else 0.5 * float(total_var)


def run_planted(yoy: np.ndarray, record: int, n_draws: int, rng) -> dict:
    yoy = np.asarray(yoy, float)
    C0 = np.cov(yoy, rowvar=False, ddof=1)
    n0, _ = tc_batch(C0[None])
    n0 = n0[0]
    add = planted_variance(n0[record], C0[record, record])
    X = np.repeat(yoy[None], n_draws, axis=0)
    X[:, :, record] += rng.standard_normal((n_draws, yoy.shape[0])) * np.sqrt(add)
    n1, s1 = tc_batch(cov_batch(X))
    d = (n1 - n0) / add                                                   # (draws, 3)
    others = [k for k in range(3) if k != record]
    return {
        "added_var": add, "old_noise_var": float(n0[record]),
        "recovery_median": float(np.median(d[:, record])),
        "recovery_p05": float(np.percentile(d[:, record], 5)),
        "recovery_p95": float(np.percentile(d[:, record], 95)),
        "share_estimate_rises": float(np.mean(d[:, record] > 0)),
        "leak_median": [float(np.median(d[:, k])) for k in others],
        "leak_p05": [float(np.percentile(d[:, k], 5)) for k in others],
        "leak_p95": [float(np.percentile(d[:, k], 95)) for k in others],
        "others": others,
    }


def holds(r: dict, lo: float = 0.75, hi: float = 1.25, leak: float = 0.25) -> bool:
    return (lo <= r["recovery_median"] <= hi) and all(abs(x) <= leak for x in r["leak_median"])
