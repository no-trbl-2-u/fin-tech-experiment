"""engine/paired.py (plan/21, chunk 21.1, acceptance A1): the paired Sharpe-difference test.

Made-up series only (the incumbent: 250 daily returns from a normal of mean 0.0004 and sd 0.01, the recipe of
the audit's check.py, seed 20261209). No bars are read.
"""
import math
import random

import numpy as np
import pytest

from engine import overfit, paired

SEED = 20261209


def _incumbent(n=250, seed=SEED):
    rng = random.Random(seed)
    return [rng.gauss(0.0004, 0.01) for _ in range(n)]


def test_identical_series_return_none_and_do_not_pass():
    b = _incumbent()
    assert paired.paired_test(b, list(b), m=1) is None


def test_scaled_copy_returns_none():
    """More market, the same Sharpe: Memmel's V is 0 up to rounding, so the closed form is 0/0."""
    b = _incumbent()
    assert paired.paired_test([1.5 * x for x in b], b, m=1) is None


def test_scaled_copy_plus_tiny_noise_is_judged_and_does_not_pass():
    b = _incumbent()
    rng = random.Random(SEED + 1)
    a = [1.5 * x + rng.gauss(0, 1e-7) for x in b]
    res = paired.paired_test(a, b, m=168)
    assert res is not None
    assert res["passed"] is False
    assert res["basis"] == "sharpe_difference_paired"
    assert res["n"] == 250 and res["m"] == 168


def test_clear_added_drift_passes():
    b = _incumbent()
    res = paired.paired_test([x + 0.002 for x in b], b, m=1)
    assert res is not None and res["passed"] is True
    assert res["statistic"] > 0 and res["diff_sharpe_ann"] > 0
    assert 0 <= res["p_value"] < 0.05


def _noisy_challenger(b, drift=0.002, sd_=0.006, seed=SEED + 2):
    rng = random.Random(seed)
    return [0.6 * x + drift + rng.gauss(0, sd_) for x in b]


def test_bar_rises_with_m_and_large_m_fails_the_same_series():
    b = _incumbent()
    a = _noisy_challenger(b)
    p = paired.paired_test(a, b, m=1)["p_value"]
    assert 1e-12 < p < 0.05                       # a finite, passing-at-1 p-value to move the bar across
    res = {m: paired.paired_test(a, b, m=m) for m in (1, 39, 168, 10 ** 12)}
    assert res[1]["passed"] is True
    assert res[10 ** 12]["passed"] is False
    assert len({r["statistic"] for r in res.values()}) == 1      # same statistic; only the bar moves
    ms = [1, 2, 5, 10, 100, 1000, 10 ** 6, 10 ** 12]
    flags = [paired.paired_test(a, b, m=m)["passed"] for m in ms]
    assert flags == sorted(flags, reverse=True)                  # once failed at some m, failed at every larger m
    cut = 0.05 / p
    assert paired.paired_test(a, b, m=max(1, int(cut) - 1))["passed"] is True
    assert paired.paired_test(a, b, m=int(cut) + 2)["passed"] is False


def test_statistic_matches_memmel_by_hand():
    rng = random.Random(7)
    b = [rng.gauss(0.0005, 0.01) for _ in range(120)]
    a = [0.5 * x + rng.gauss(0.0006, 0.008) for x in b]
    n = len(a)
    sa, sb = overfit.sd(a), overfit.sd(b)
    sh_a, sh_b = overfit.mean(a) / sa, overfit.mean(b) / sb
    ma, mb = overfit.mean(a), overfit.mean(b)
    r = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (n - 1) / (sa * sb)
    v = 2 - 2 * r + 0.5 * (sh_a ** 2 + sh_b ** 2 - 2 * sh_a * sh_b * r ** 2)
    z = (sh_a - sh_b) / math.sqrt(v / n)
    res = paired.paired_test(a, b, m=4)
    assert res["statistic"] == pytest.approx(z, rel=1e-12)
    assert res["diff_sharpe_ann"] == pytest.approx((sh_a - sh_b) * math.sqrt(252), rel=1e-12)
    assert res["p_value"] == pytest.approx(overfit.ND.cdf(-z), rel=1e-6, abs=1e-12)
    assert res["passed"] == (res["p_value"] < 0.05 / 4)
    assert set(res) == {"statistic", "diff_sharpe_ann", "p_value", "n", "m", "passed", "basis", "min_lead_ann"}
    assert res["min_lead_ann"] == 0.0


def test_a_worse_challenger_has_negative_statistic_and_does_not_pass():
    b = _incumbent()
    res = paired.paired_test([x - 0.002 for x in b], b, m=1)
    assert res["statistic"] < 0 and res["passed"] is False


def test_m_is_required_and_keyword_only():
    b = _incumbent()
    with pytest.raises(TypeError):
        paired.paired_test(b, b)
    with pytest.raises(TypeError):
        paired.paired_test(b, b, 1)


@pytest.mark.parametrize("m", [0, -1, 1.5, True, None])
def test_bad_m_is_refused(m):
    b = _incumbent()
    with pytest.raises((TypeError, ValueError)):
        paired.paired_test([x + 0.002 for x in b], b, m=m)


def test_unequal_lengths_return_none():
    b = _incumbent()
    assert paired.paired_test(b[:-1], b, m=1) is None


def test_under_three_sessions_return_none():
    assert paired.paired_test([0.01, 0.02], [0.0, 0.01], m=1) is None
    assert paired.paired_test([], [], m=1) is None


def test_flat_series_return_none():
    b = _incumbent()
    assert paired.paired_test([0.001] * 250, b, m=1) is None
    assert paired.paired_test(b, [0.0] * 250, m=1) is None


def test_constant_not_exact_in_float_returns_none():
    """The mean of a constant rounds by an ulp, so sd is ~1e-19 and the Sharpe ~1e17: not judged."""
    b = _incumbent(60)
    assert paired.paired_test([0.0006580723405456628] * 60, b, m=168) is None
    assert paired.paired_test(b, [0.0006580723405456628] * 60, m=168) is None
    c = _incumbent(504)
    assert paired.paired_test(c, [0.0005187579749392317] * 504, m=1) is None
    assert paired.paired_test([0.0005187579749392317] * 504, c, m=1) is None


@pytest.mark.parametrize("alpha", [float("inf"), float("nan"), 5, 1, 0, -0.05, True, "0.05", None])
def test_bad_alpha_is_refused(alpha):
    b = _incumbent()
    with pytest.raises((ValueError, TypeError)):
        paired.paired_test([x + 0.002 for x in b], b, m=1, alpha=alpha)


def test_non_finite_returns_none():
    b = _incumbent()
    a = [x + 0.002 for x in b]
    a[3] = float("nan")
    assert paired.paired_test(a, b, m=1) is None


# ---------------------------------------------------------------------------------------------------------
# plan/30, chunk 30.1: the look boundary's input (`z_bound`), the minimum lead (`min_lead_ann`), `t_to_z`.
# ---------------------------------------------------------------------------------------------------------

def _frozen_21_1(challenger, incumbent, *, m, alpha=0.05):
    """21.1's paired_test, frozen as it was built (the dict the new keywords must leave unchanged)."""
    n = len(challenger)
    sa, sb = overfit.sd(challenger), overfit.sd(incumbent)
    ma, mb = overfit.mean(challenger), overfit.mean(incumbent)
    a, b = ma / sa, mb / sb
    cov = sum((x - ma) * (y - mb) for x, y in zip(challenger, incumbent)) / (n - 1)
    r = max(-1.0, min(1.0, cov / (sa * sb)))
    v = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
    z = (a - b) / math.sqrt(v / n)
    p = 0.5 * math.erfc(z / math.sqrt(2))
    return {"statistic": z, "diff_sharpe_ann": (a - b) * math.sqrt(252), "p_value": p, "n": n, "m": m,
            "passed": p < alpha / m, "basis": "sharpe_difference_paired"}


def test_defaults_keep_every_key_of_21_1_on_20_seeded_pairs():
    for i in range(20):
        rng = random.Random(SEED + 100 + i)
        b = [rng.gauss(0.0004, 0.01) for _ in range(80 + 10 * i)]
        a = [0.5 * x + rng.gauss(0.0006, 0.008) for x in b]
        got = paired.paired_test(a, b, m=7)
        want = _frozen_21_1(a, b, m=7)
        assert got.pop("min_lead_ann") == 0.0
        assert got == want
        explicit = paired.paired_test(a, b, m=7, min_lead_ann=0.0, z_bound=None)
        assert explicit.pop("min_lead_ann") == 0.0 and explicit == want


def _degenerate_series():
    """The audit's degenerate.py draw order: series 60, its noise draw, then series 250 (the third draw)."""
    rng = np.random.default_rng(20261208)
    r60 = [float(x) for x in rng.normal(0.7 / 252, 0.15 / math.sqrt(252), 60)]
    rng.standard_normal(60)
    r250 = [float(x) for x in rng.normal(0.7 / 252, 0.15 / math.sqrt(252), 250)]
    return r60, r250


def test_copy_plus_1e_6_a_day_passes_at_d0_and_not_at_d_point_2():
    for r in _degenerate_series():
        n = len(r)
        ch = [x + 1e-6 for x in r]
        res = paired.paired_test(ch, r, m=168)
        assert res["passed"] is True
        assert res["statistic"] == pytest.approx(math.sqrt(2 * n), abs=1e-3)
        res2 = paired.paired_test(ch, r, m=168, min_lead_ann=0.2)
        assert res2["passed"] is False and res2["min_lead_ann"] == 0.2
        assert res2["statistic"] < 0


def test_cent_rounded_curve_copy_plus_1e_6_passes_at_d0_and_not_at_d_point_2():
    _, r = _degenerate_series()
    eq_i = np.round(2000 * np.cumprod(np.r_[1, 1 + np.array(r)]), 2)
    eq_c = np.round(2000 * np.cumprod(np.r_[1, 1 + np.array(r) + 1e-6]), 2)
    ri, rc = list(eq_i[1:] / eq_i[:-1] - 1), list(eq_c[1:] / eq_c[:-1] - 1)
    res = paired.paired_test(rc, ri, m=168)
    assert res["n"] == 250 and res["passed"] is True
    assert res["statistic"] == pytest.approx(6.589497, abs=1e-6)
    assert paired.paired_test(rc, ri, m=168, min_lead_ann=0.2)["passed"] is False


def test_a_real_lead_is_not_refused_with_a_floor():
    rng = random.Random(SEED + 5)
    b = [rng.gauss(0.0004, 0.01) for _ in range(500)]
    lift = 1.0 * 0.01 / math.sqrt(252)            # a yearly Sharpe lead of 1 at the incumbent's daily sd
    a = [x + lift + rng.gauss(0, 0.001) for x in b]
    res = paired.paired_test(a, b, m=1, min_lead_ann=0.2)
    assert res["passed"] is True and res["statistic"] > 5


def test_min_lead_shifts_the_statistic_by_d_over_sqrt_252_over_the_standard_error():
    b = _incumbent()
    a = _noisy_challenger(b)
    base = paired.paired_test(a, b, m=1)
    res = paired.paired_test(a, b, m=1, min_lead_ann=0.5)
    ma, mb = overfit.mean(a), overfit.mean(b)
    sa, sb = overfit.sd(a), overfit.sd(b)
    # statistic = (lead - d/sqrt252) / se_daily, so the difference of statistics is d/sqrt252 / se_daily
    se_daily = (ma / sa - mb / sb) / base["statistic"]
    assert res["statistic"] == pytest.approx(base["statistic"] - 0.5 / math.sqrt(252) / se_daily, rel=1e-9)
    assert res["diff_sharpe_ann"] == base["diff_sharpe_ann"]
    assert res["p_value"] > base["p_value"]


def test_z_bound_decides_passed_not_alpha_over_m():
    b = _incumbent()
    a = _noisy_challenger(b)
    base = paired.paired_test(a, b, m=1)
    z = base["statistic"]
    assert paired.paired_test(a, b, m=10 ** 9, z_bound=z - 1e-9)["passed"] is True      # m alone would refuse
    assert paired.paired_test(a, b, m=1, z_bound=z + 1e-9)["passed"] is False           # alpha/m alone would pass
    assert paired.paired_test(a, b, m=1, z_bound=z)["passed"] is True                   # at or above
    res = paired.paired_test(a, b, m=3, alpha=0.2, z_bound=1.0)
    assert res["m"] == 3 and res["passed"] is (res["statistic"] >= 1.0)


def test_none_cases_never_pass_even_with_a_z_bound():
    b = _incumbent()
    assert paired.paired_test(b, list(b), m=1, z_bound=-1e9) is None


@pytest.mark.parametrize("d", [-0.1, float("nan"), float("inf"), True, "0.2", None])
def test_bad_min_lead_is_refused(d):
    b = _incumbent()
    with pytest.raises((ValueError, TypeError)):
        paired.paired_test([x + 0.002 for x in b], b, m=1, min_lead_ann=d)


@pytest.mark.parametrize("zb", [float("nan"), True, "1", [1.0]])
def test_bad_z_bound_is_refused(zb):
    b = _incumbent()
    with pytest.raises((ValueError, TypeError)):
        paired.paired_test([x + 0.002 for x in b], b, m=1, z_bound=zb)


# ---- t_to_z -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("t", [-3, -0.5, 0, 0.5, 3, 30])
def test_t_to_z_is_exact_for_one_degree_of_freedom(t):
    q = 0.5 - math.atan(t) / math.pi                     # the Cauchy's upper tail
    assert paired.t_to_z(t, 1) == pytest.approx(-overfit.ND.inv_cdf(q), abs=1e-9)


def test_t_to_z_rises_with_t_and_is_zero_at_zero():
    for df in (1, 2, 5, 59, 251):
        zs = [paired.t_to_z(t, df) for t in (-6, -3, -1, -0.1, 0, 0.1, 1, 3, 6, 40)]
        assert zs == sorted(zs) and len(set(zs)) == len(zs)
        assert paired.t_to_z(0, df) == pytest.approx(0.0, abs=1e-12)


def test_t_to_z_is_odd_and_a_known_value():
    assert paired.t_to_z(-2.5, 7) == pytest.approx(-paired.t_to_z(2.5, 7), abs=1e-9)
    # t table: the one-sided 5% point of t with 10 df is 1.812461; the 2.5% point of t with 2 df is 4.302653
    assert paired.t_to_z(1.812461, 10) == pytest.approx(1.6448536, abs=1e-5)
    assert paired.t_to_z(4.302653, 2) == pytest.approx(1.959964, abs=1e-5)


def test_t_to_z_is_close_to_t_at_a_million_degrees_of_freedom():
    for t in (-2, 2):
        assert paired.t_to_z(t, 1_000_000) == pytest.approx(t, abs=1e-3)


def test_t_to_z_far_tail_and_limits():
    assert paired.t_to_z(1e300, 3) > 30
    assert paired.t_to_z(float("inf"), 5) == math.inf
    assert paired.t_to_z(float("-inf"), 5) == -math.inf
    assert paired.t_to_z(10, 59) < 10 and paired.t_to_z(10, 59) > 5      # heavy tail: z below t


@pytest.mark.parametrize("t,df", [(float("nan"), 5), (1.0, 0), (1.0, -3), (1.0, float("nan")), (1.0, True)])
def test_t_to_z_bad_input_is_refused(t, df):
    with pytest.raises((ValueError, TypeError)):
        paired.t_to_z(t, df)
