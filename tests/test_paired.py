"""engine/paired.py (plan/21, chunk 21.1, acceptance A1): the paired Sharpe-difference test.

Made-up series only (the incumbent: 250 daily returns from a normal of mean 0.0004 and sd 0.01, the recipe of
the audit's check.py, seed 20261209). No bars are read.
"""
import math
import random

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
    assert set(res) == {"statistic", "diff_sharpe_ann", "p_value", "n", "m", "passed", "basis"}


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
