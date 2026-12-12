"""Joint lag (v6 proposal; FINAL_BAR.md, section D).

The Fitted lag (glossary v5) picks each importer's lag by its YoY correlation with the Exporter record alone, so the
importer is lined up with the exporter's own timing, errors included.  The Joint lag picks the (China, EU27) pair
together, using both other records:

    J(Lc, Le) = mean( corr(YoY M(Lc,Le), YoY E),  corr(YoY M(Lc,Le), YoY S) )

on export months January 2019 to September 2024 (the Fit window of the Fitted lag), each lag 0 to 3 months, ties to
the smaller total lag.  M(Lc, Le) at export month t = China tonnes recorded at t + Lc + EU27 tonnes recorded at t + Le.
"""
from __future__ import annotations

import itertools
import numpy as np
import pandas as pd

LAGS = (0, 1, 2, 3)
FIT_START, FIT_END = pd.Timestamp("2019-01-01"), pd.Timestamp("2024-09-01")


def importer_at_lags(df: pd.DataFrame, country: str, lag_china: int, lag_eu: int) -> pd.Series:
    """Importer record re-aligned with the given lags, indexed by export month (NaN if either part is missing)."""
    d = df[df["country"] == country].set_index("month").sort_index()
    cal = pd.date_range(d.index.min(), d.index.max(), freq="MS")
    d = d.reindex(cal)
    china = d["china_raw_t"].shift(-lag_china)
    eu = d["eu_raw_t"].shift(-lag_eu)
    return china + eu


def _yoy(s: pd.Series) -> pd.Series:
    return s - s.shift(12)


def lag_grid(df: pd.DataFrame, country: str, start=FIT_START, end=FIT_END) -> pd.DataFrame:
    """All 16 lag pairs with corr to exporter, corr to ships and the joint score J."""
    d = df[df["country"] == country].set_index("month").sort_index()
    cal = pd.date_range(d.index.min(), d.index.max(), freq="MS")
    d = d.reindex(cal)
    dE, dS = _yoy(d["exporter_t"]), _yoy(d["ship_t"])
    rows = []
    for lc, le in itertools.product(LAGS, LAGS):
        dM = _yoy(importer_at_lags(df, country, lc, le))
        w = pd.DataFrame({"E": dE, "S": dS, "M": dM}).loc[start:end].dropna()
        rME, rMS = w["M"].corr(w["E"]), w["M"].corr(w["S"])
        rows.append({"country": country, "lag_china": lc, "lag_eu": le, "n": len(w),
                     "corr_M_E": rME, "corr_M_S": rMS, "joint_score": (rME + rMS) / 2})
    return pd.DataFrame(rows)


def choose_joint_lag(grid: pd.DataFrame) -> tuple[int, int]:
    g = grid.assign(total=grid["lag_china"] + grid["lag_eu"])
    best = g["joint_score"].max()
    top = g[np.isclose(g["joint_score"], best, rtol=0, atol=1e-12)].sort_values(["total", "lag_china"])
    r = top.iloc[0]
    return int(r["lag_china"]), int(r["lag_eu"])


def table_with_lags(df: pd.DataFrame, lags: dict) -> pd.DataFrame:
    """Copy of the side-by-side table with importer_aligned_total_t rebuilt for {country: (lag_china, lag_eu)}."""
    out = df.copy()
    for c, (lc, le) in lags.items():
        m = importer_at_lags(df, c, lc, le)
        idx = out.index[out["country"] == c]
        out.loc[idx, "importer_aligned_total_t"] = m.reindex(out.loc[idx, "month"]).to_numpy()
        out.loc[idx, "lag_china"], out.loc[idx, "lag_eu"] = lc, le
    return out


def timing_check(lag: int, low: int, high: int) -> bool:
    """Glossary: Timing check passes if the lag lies inside the Sailing time range."""
    return low <= lag <= high
