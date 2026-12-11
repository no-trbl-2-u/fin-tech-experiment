"""Group-sequential boundaries for the paired test's daily looks (plan/30, chunk 30.1, D129 and D130).

`spending_bounds(alpha, looks)` gives one upper z boundary per look, for a one-sided test whose chance of
crossing any of them under no edge is `alpha`. The spending function is the Lan-DeMets one of O'Brien-Fleming
type, a(t) = 2 - 2 Phi(z_{1 - alpha/2} / sqrt t), t the look's share of the last look (returns at the look over
returns at the last), worked out by recursive numerical integration (Armitage, McPherson and Rowe 1969; Lan and
DeMets 1983, Biometrika 70(3)).

Method, on the Brownian scale (B(t), variance t): the density of B is held on a grid of spacing 0.004 from -9 to
12 (the grid of the audit's `obf_bounds`, proofs/sim-paired/variants.py). The first look's boundary is the exact
normal quantile. At each later look the chance of crossing is the sum over the grid of the carried mass times the
normal upper tail of the step from that grid point to the boundary, so it is a smooth function of the boundary;
60 bisection steps on z in [-2, 40] make it equal the spend of the look. The mass is then carried to the look by
convolution with the normal density of the step variance (cut at 10 standard deviations) and set to 0 above the
boundary. A look whose spend is 1e-300 or less gets the boundary 40.

Not read by the loop's decision step. numpy and the standard library only; deterministic.
"""
import math
from statistics import NormalDist

import numpy as np

_ND = NormalDist()
GRID = 0.004
S_LO, S_HI = -9.0, 12.0
Z_LO, Z_HI = -2.0, 40.0
BISECTIONS = 60
CUT_SD = 10.0
NO_SPEND = 1e-300
_ERFC = math.erfc
_SQRT2 = math.sqrt(2.0)


def spending_bounds(alpha, looks):
    """One upper z boundary per look. `looks` is a strictly rising list of return counts (positive ints)."""
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not (0 < alpha < 1):
        raise ValueError(f"alpha must be a real number with 0 < alpha < 1, got {alpha!r}")
    looks = list(looks)
    if not looks or any(isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1 for n in looks):
        raise ValueError("looks must be a non-empty list of positive integers (return counts)")
    if any(b <= a for a, b in zip(looks, looks[1:])):
        raise ValueError("looks must be strictly rising")
    last = float(looks[-1])
    t = [n / last for n in looks]
    za = _ND.inv_cdf(1.0 - alpha / 2.0)
    spend = [_ERFC(za / math.sqrt(x) / _SQRT2) for x in t]     # 2 - 2 Phi(u), exact in the tail
    spend[-1] = alpha

    s = np.arange(S_LO, S_HI, GRID)
    bounds, f, prev_t, spent = [], None, 0.0, 0.0
    for k, tk in enumerate(t):
        target = spend[k] - spent
        sqrt_tk = math.sqrt(tk)
        if f is None:
            c = -_ND.inv_cdf(target) if target > NO_SPEND else Z_HI
            f = np.exp(-s * s / (2.0 * tk)) / math.sqrt(2.0 * math.pi * tk)
        else:
            dv = tk - prev_t
            if target <= NO_SPEND:
                c = Z_HI
            else:
                c = _solve(f, s, dv, target, sqrt_tk)
            f = _carry(f, dv)
        bounds.append(float(c))
        f = np.where(s > c * sqrt_tk, 0.0, f)
        spent = spend[k]
        prev_t = tk
    return bounds


def _carry(f, dv):
    """The density one step later: convolution with the normal density of variance dv (cut at 10 sd)."""
    sd = math.sqrt(dv)
    half = int(math.ceil(CUT_SD * sd / GRID))
    x = np.arange(-half, half + 1) * GRID
    kern = np.exp(-x * x / (2.0 * dv)) / math.sqrt(2.0 * math.pi * dv)
    return np.convolve(f, kern)[half:half + len(f)] * GRID


def _solve(f, s, dv, target, sqrt_tk):
    """The z at which the chance of crossing at this look equals `target` (smooth in z, by bisection)."""
    sd = math.sqrt(dv)
    width = CUT_SD * sd
    tail_mass = np.concatenate([np.cumsum(f[::-1])[::-1], [0.0]]) * GRID     # mass at grid points i.. (to the end)
    inv = 1.0 / (sd * _SQRT2)

    def cross(z):
        b = z * sqrt_tk
        lo = int(np.searchsorted(s, b - width))
        hi = int(np.searchsorted(s, b + width))
        mid = f[lo:hi]
        win = 0.5 * np.fromiter(map(_ERFC, ((b - s[lo:hi]) * inv).tolist()), float, count=hi - lo)   # the same IEEE arithmetic, in one numpy step
        return tail_mass[hi] + float(np.dot(mid, win)) * GRID

    lo, hi = Z_LO, Z_HI
    for _ in range(BISECTIONS):
        mid = (lo + hi) / 2.0
        if cross(mid) > target:
            lo = mid
        else:
            hi = mid
    return hi
