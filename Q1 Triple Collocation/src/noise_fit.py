"""Pair residuals, the Three cornered hat and the Fitted noise (FINAL_BAR.md, sections A and F).

Glossary terms (v5, with v6 proposals marked):
    Log ratio       g = 100 ln(x / y), here for any pair of records (v6 widens v5's "against the exporter")
    Pair residual   (v6) g minus that calendar year's mean of g, years with at least 6 months
    Three cornered hat (v6) per-record noise from the three Pair residual variances
    Fitted noise    (v6) noise_t = sigma * level_ref * (level_t/level_ref)^beta * eps_t,
                    eps_t = phi eps_(t-1) + sqrt(1-phi^2) eta_t, eta_t ~ Student-t(nu) with variance 1

All in log points (100 x natural log): 5 log points is about a 5% gap.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from table_io import DEFAULT_EXCLUDE_FLAGS, _tokens

RECORDS = {"E": "exporter_t", "M": "importer_aligned_total_t", "S": "ship_t"}
PAIRS = (("S", "E"), ("M", "E"), ("M", "S"))        # numerator, denominator
PAIR_NAMES = tuple(f"{a}/{b}" for a, b in PAIRS)
HIGHER_SPI = ("AUS", "BRA", "PER", "ZAF")            # glossary: Higher SPI group
MIN_MONTHS_PER_YEAR = 6


def window_levels(df: pd.DataFrame, country: str, start="2019-01-01", end="2024-12-01",
                  exclude_flags=DEFAULT_EXCLUDE_FLAGS, importer_col=None) -> pd.DataFrame:
    """Monthly levels E, M, S for one country on a full calendar, flagged months blanked."""
    d = df[df["country"] == country].set_index("month").reindex(pd.date_range(start, end, freq="MS"))
    cols = dict(RECORDS)
    if importer_col is not None:
        cols["M"] = importer_col
    out = pd.DataFrame({k: pd.to_numeric(d[c], errors="coerce") for k, c in cols.items()}, index=d.index)
    bad = d["flag"].astype("object").fillna("").map(lambda f: any(t in exclude_flags for t in _tokens(f)))
    out.loc[bad.to_numpy(), :] = np.nan
    return out


def log_ratio(x, y) -> np.ndarray:
    """g = 100 ln(x / y); NaN where either value is missing, zero or negative."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        g = 100.0 * np.log(x / y)
    g[~((x > 0) & (y > 0))] = np.nan
    return g


def pair_residuals(levels: pd.DataFrame, complete_only: bool = True) -> pd.DataFrame:
    """Pair residuals for the three pairs, one column each, indexed by month.

    complete_only: keep only months where all three records exist, so the three pairs use the same months
    (needed for the Three cornered hat).  Each year's mean is removed per pair; years with fewer than
    MIN_MONTHS_PER_YEAR usable months are dropped.
    """
    lv = levels.copy()
    if complete_only:
        lv = lv[(lv > 0).all(axis=1)]
    g = pd.DataFrame({f"{a}/{b}": log_ratio(lv[a], lv[b]) for a, b in PAIRS}, index=lv.index)
    if complete_only:
        g = g.dropna()
    yr = g.index.year
    n = g.groupby(yr).transform("count")
    u = g - g.groupby(yr).transform("mean")
    u[n < MIN_MONTHS_PER_YEAR] = np.nan
    return u.dropna(how="all")


def hat_from_residuals(u: np.ndarray) -> np.ndarray:
    """Three cornered hat: per-record noise variance (E, M, S) from an (n, 3) array of Pair residuals
    in PAIRS order (S/E, M/E, M/S).  Within-year demeaned data: variance uses n minus the number of years,
    which the caller handles by passing ddof via `pooled_var`.  Returns variances in log points squared."""
    v_se, v_me, v_ms = pooled_var(u)
    return np.array([(v_se + v_me - v_ms) / 2, (v_me + v_ms - v_se) / 2, (v_se + v_ms - v_me) / 2])


def pooled_var(u: np.ndarray) -> np.ndarray:
    """Mean square of already-demeaned residuals, column by column (NaN ignored)."""
    u = np.asarray(u, float)
    return np.nanmean(u ** 2, axis=0)


def hat_bootstrap(u: np.ndarray, n_boot: int, block_len: int, rng, level: float = 0.90):
    """Block bootstrap of the hat over months.  Returns (lo, hi, share_negative) for the noise sd
    (log points); negative variances count as 0 sd in the interval and are counted."""
    from study import block_bootstrap_indices
    u = np.asarray(u, float)
    idx = block_bootstrap_indices(u.shape[0], block_len, n_boot, rng)
    v = np.nanmean(u[idx] ** 2, axis=1)                                   # (B, 3) pair variances
    hat = np.stack([(v[:, 0] + v[:, 1] - v[:, 2]) / 2, (v[:, 1] + v[:, 2] - v[:, 0]) / 2,
                    (v[:, 0] + v[:, 2] - v[:, 1]) / 2], axis=1)
    sd = np.sqrt(np.clip(hat, 0, None))
    a = (1 - level) / 2 * 100
    lo, hi = np.percentile(sd, [a, 100 - a], axis=0)
    return lo, hi, (hat < 0).mean(axis=0)


def lag1_autocorr(u: pd.Series) -> float:
    """Lag-1 autocorrelation using only consecutive months inside the same year (the residual is
    demeaned within year, so pairs across a year boundary are not used)."""
    s = u.dropna()
    idx = s.index
    prev = s.shift(1)
    ok = (idx.to_series().diff().dt.days.between(27, 32)).to_numpy() & (idx.year == (idx - pd.DateOffset(months=1)).year)
    a, b = s.to_numpy()[ok], prev.to_numpy()[ok]
    if len(a) < 10:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def annual_dispersion(u: pd.Series) -> pd.Series:
    """Sample sd of the Pair residual within each year (same as the sd of g within the year)."""
    s = u.dropna()
    return s.groupby(s.index.year).std(ddof=1)


def exporter_size(levels: pd.DataFrame) -> pd.Series:
    """Mean monthly Exporter record tonnage per year, in Mt (glossary: Exporter size)."""
    e = levels["E"].dropna()
    return e.groupby(e.index.year).mean() / 1e6


def fit_noise_shape(resid_by_country: dict, levels_by_country: dict) -> dict:
    """Fitted noise shape (nu, phi, beta) from all countries' Pair residuals (FINAL_BAR.md, A)."""
    # nu: Student-t on standardised residuals pooled over all country-pairs (loc 0, scale free)
    z = []
    for u in resid_by_country.values():
        for c in u.columns:
            s = u[c].dropna().to_numpy()
            if len(s) >= 12:
                z.append(s / s.std(ddof=1))
    z = np.concatenate(z)
    nu, _, scale = stats.t.fit(z, floc=0.0)
    # phi: median lag-1 autocorrelation over country-pairs
    phis = {(k, c): lag1_autocorr(u[c]) for k, u in resid_by_country.items() for c in u.columns}
    phi = float(np.nanmedian(list(phis.values())))
    # beta: ln(annual dispersion) on ln(exporter size), Higher SPI group, pair intercepts
    rows = []
    for k in HIGHER_SPI:
        if k not in resid_by_country:
            continue
        F = exporter_size(levels_by_country[k])
        for c in resid_by_country[k].columns:
            s = annual_dispersion(resid_by_country[k][c])
            for y, v in s.items():
                if y in F.index and v > 0:
                    rows.append((c, np.log(F[y]), np.log(v)))
    t = pd.DataFrame(rows, columns=["pair", "lnF", "lns"])
    X = np.column_stack([t["lnF"]] + [(t["pair"] == p).astype(float) for p in PAIR_NAMES])
    coef, *_ = np.linalg.lstsq(X, t["lns"].to_numpy(), rcond=None)
    slope = float(coef[0])
    resid = t["lns"].to_numpy() - X @ coef
    se = float(np.sqrt(resid @ resid / (len(t) - X.shape[1]) * np.linalg.inv(X.T @ X)[0, 0]))
    beta_raw = 1.0 + slope
    return {
        "nu": float(nu), "t_scale": float(scale), "n_resid": int(len(z)),
        "excess_kurtosis": float(stats.kurtosis(z, fisher=True)),
        "phi": phi, "phi_by_pair": phis,
        "slope_lns_on_lnF": slope, "slope_se": se, "n_country_years": int(len(t)),
        "beta_raw": beta_raw, "beta": float(np.clip(beta_raw, 0.0, 1.0)),
    }
