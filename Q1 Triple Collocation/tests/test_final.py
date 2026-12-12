"""Tests for the final Q1 analyses: noise_fit, joint_lag, real_table_test, twins, fitted noise shape."""
import numpy as np
import pandas as pd
import pytest

from fake_data import SimSpec, simulate, shaped_unit_noise, realized_noise_levels
import noise_fit as nf
import joint_lag as jl
import real_table_test as rt
import twins as tw
from triple_collocation import yoy_changes


def test_shaped_noise_has_unit_variance_and_persistence():
    rng = np.random.default_rng(1)
    z = shaped_unit_noise(200_000, 1, 8.0, -0.3, rng)[:, 0]
    assert abs(z.var() - 1) < 0.02
    assert abs(np.corrcoef(z[1:], z[:-1])[0, 1] + 0.3) < 0.01


def test_default_spec_is_unchanged_gaussian():
    a = simulate(SimSpec(), seed=5).records_levels
    b = simulate(SimSpec(noise_nu=None, noise_phi=0.0, noise_beta=0.0), seed=5).records_levels
    assert np.array_equal(a, b)


def test_planted_level_kept_with_persistent_noise():
    spec = SimSpec(n_months=4000, noise_levels=(0.3, 0.3, 0.3), noise_nu=10.0, noise_phi=-0.3)
    r = realized_noise_levels(simulate(spec, seed=2))
    assert np.allclose(r, 0.3, rtol=0.08)


def test_log_ratio_drops_zero_and_missing():
    g = nf.log_ratio([100, 0, np.nan, 50], [100, 10, 10, 100])
    assert g[0] == 0 and np.isnan(g[1]) and np.isnan(g[2]) and np.isclose(g[3], 100 * np.log(0.5))


def test_hat_recovers_known_noise():
    rng = np.random.default_rng(3)
    n = 20000
    e = rng.standard_normal((n, 3)) * np.array([2.0, 8.0, 4.0])        # E, M, S noise in log points
    u = np.column_stack([e[:, 2] - e[:, 0], e[:, 1] - e[:, 0], e[:, 1] - e[:, 2]])   # S/E, M/E, M/S
    h = nf.hat_from_residuals(u)
    assert np.allclose(np.sqrt(h), [2.0, 8.0, 4.0], rtol=0.05)


def test_pair_residuals_remove_year_mean():
    idx = pd.date_range("2019-01-01", "2020-12-01", freq="MS")
    lv = pd.DataFrame({"E": 100.0, "M": np.r_[np.full(12, 70.0), np.full(12, 80.0)], "S": 95.0}, index=idx)
    u = nf.pair_residuals(lv)
    assert np.allclose(u.to_numpy(), 0)        # a scale that changes between years is not noise


def _toy_table():
    months = pd.date_range("2019-01-01", "2024-12-01", freq="MS")
    rng = np.random.default_rng(0)
    truth = 100 + np.cumsum(rng.standard_normal(len(months) + 3))
    china_raw = 0.7 * truth[: len(months)]                              # recorded 2 months after export ...
    china_raw = np.r_[np.full(2, np.nan), china_raw[:-2]]
    eu_raw = np.r_[np.full(1, np.nan), 0.1 * truth[: len(months) - 1]]  # ... EU 1 month after
    return pd.DataFrame({"country": "XXX", "month": months, "exporter_t": truth[: len(months)],
                         "ship_t": 0.95 * truth[: len(months)], "china_raw_t": china_raw, "eu_raw_t": eu_raw,
                         "importer_aligned_total_t": np.nan, "lag_china": 0, "lag_eu": 0, "flag": ""})


def test_joint_lag_finds_planted_lags():
    df = _toy_table()
    assert jl.choose_joint_lag(jl.lag_grid(df, "XXX")) == (2, 1)


def test_table_with_lags_rebuilds_importer():
    df = _toy_table()
    out = jl.table_with_lags(df, {"XXX": (2, 1)})
    m = out["importer_aligned_total_t"].to_numpy()
    ok = np.isfinite(m)
    assert np.allclose(m[ok], 0.8 * df["exporter_t"].to_numpy()[ok])


def test_planted_test_charges_the_right_record():
    rng = np.random.default_rng(4)
    s = rng.standard_normal(60)
    yoy = np.column_stack([s + 0.3 * rng.standard_normal(60), s + 0.6 * rng.standard_normal(60),
                           s + 0.9 * rng.standard_normal(60)])
    r = rt.run_planted(yoy, 2, 2000, rng)
    assert 0.9 < r["recovery_median"] < 1.1 and all(abs(x) < 0.1 for x in r["leak_median"])


def test_twin_runs_and_scores():
    rng = np.random.default_rng(6)
    truth = 100 + 10 * np.sin(np.arange(72) / 12 * 2 * np.pi) + np.cumsum(rng.standard_normal(72))
    out = tw.run_twin(truth, [1, 0.7, 0.95], [3, 8, 5], {"nu": 10, "phi": -0.3, "beta": 0.6}, 20, 50, rng)
    s = tw.score_twin(out)
    assert set(s["checks"]) == {"coverage_importer", "coverage_ships", "bias_importer", "bias_ships", "wrong_call"}
