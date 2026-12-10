"""engine/paired_bounds.py (plan/30, chunk 30.1, acceptance A1): the spending boundary for daily looks.

Made-up Gaussian walks only (seed 20261209). No bars are read."""
import math
import time
from statistics import NormalDist

import numpy as np
import pytest

from engine.paired_bounds import spending_bounds

ND = NormalDist()
SEED = 20261209
ALPHAS = [0.05, 0.05 / 7, 0.05 / 168]


def _crossing_two_looks(alpha, looks):
    """P(Z1 > c1 or Z2 > c2), (Z1, Z2) standard bivariate normal with correlation sqrt(n1/n2), by quadrature."""
    c1, c2 = spending_bounds(alpha, looks)
    r = math.sqrt(looks[0] / looks[1])
    z = np.linspace(-12.0, c1, 400001)
    pdf = np.exp(-z * z / 2) / math.sqrt(2 * math.pi)
    s = math.sqrt(1 - r * r)
    arg = (c2 - r * z) / s
    from math import erfc
    sf = np.array([0.5 * erfc(a / math.sqrt(2)) for a in arg[::100]])
    # integrate P(Z1 <= c1, Z2 > c2) on the thinned grid
    zt, pt = z[::100], pdf[::100]
    inner = np.trapezoid(pt * sf, zt)
    return (1 - ND.cdf(c1)) + inner


def test_one_look_is_the_normal_quantile():
    for alpha in ALPHAS + [0.01, 0.2]:
        (b,) = spending_bounds(alpha, [252])
        assert b == pytest.approx(ND.inv_cdf(1 - alpha), abs=1e-9)


@pytest.mark.parametrize("alpha", ALPHAS)
def test_two_looks_cross_with_chance_alpha(alpha):
    looks = [60, 252]
    got = _crossing_two_looks(alpha, looks)
    assert abs(got - alpha) <= 1e-5
    assert abs(got - alpha) <= 0.01 * alpha
    b1, b2 = spending_bounds(alpha, looks)
    assert b1 > b2                                   # falls from look to look


@pytest.mark.parametrize("alpha", ALPHAS)
def test_daily_boundaries_fall_from_look_to_look(alpha):
    looks = list(range(60, 253))
    b = spending_bounds(alpha, looks)
    assert len(b) == len(looks)
    # Daily steps spend so little at the first look that the second boundary can sit a hair above the first
    # (not a grid effect: it holds at grid 0.001); from the second look on every boundary falls.
    assert all(x > y for x, y in zip(b[1:], b[2:]))
    assert b[0] > b[-1] and b[1] > b[-1]
    assert b[-1] > ND.inv_cdf(1 - alpha)             # the last look still pays for the earlier ones


@pytest.mark.parametrize("alpha", [0.05, 0.05 / 7])
def test_daily_looks_60_to_252_hold_alpha_in_50000_gaussian_walks(alpha):
    looks = list(range(60, 253))
    b = np.array(spending_bounds(alpha, looks))
    rng = np.random.default_rng(SEED)
    n_paths = 50_000
    crossed = np.zeros(n_paths, bool)
    for lo in range(0, n_paths, 10_000):
        steps = rng.standard_normal((10_000, 252))
        s = np.cumsum(steps, axis=1)
        n = np.array(looks)
        z = s[:, n - 1] / np.sqrt(n)
        crossed[lo:lo + 10_000] = (z >= b).any(axis=1)
    share = crossed.mean()
    assert abs(share - alpha) <= 4 * math.sqrt(alpha * (1 - alpha) / n_paths)


def test_deterministic_and_input_checks():
    a = spending_bounds(0.05, list(range(60, 130)))
    assert a == spending_bounds(0.05, list(range(60, 130)))
    assert all(isinstance(x, float) for x in a)
    for bad in ([], [60, 60], [100, 60], [0, 5], [60.5, 100]):
        with pytest.raises(ValueError):
            spending_bounds(0.05, bad)
    for bad in (0, 1, -0.1, float("nan"), True):
        with pytest.raises(ValueError):
            spending_bounds(bad, [60, 120])


def test_445_looks_run_in_seconds():
    t0 = time.perf_counter()
    b = spending_bounds(0.05 / 7, list(range(60, 505)))
    assert len(b) == 445
    assert time.perf_counter() - t0 < 60
