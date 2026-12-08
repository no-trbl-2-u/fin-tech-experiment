"""Checks of variants.py against plain-Python versions and the repo's own functions. Seed 20261208.

PYTHONPATH=. python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/check.py   (from the repo root)
Writes check.json beside this file.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import variants as V  # noqa: E402
from engine import overfit  # noqa: E402

C = V.C
rng = np.random.default_rng(20261208)
out = {}


def py_paired(ch, inc, m=1, alpha=0.05):
    """spec 21 contract, plain Python, standard library + overfit.mean/sd."""
    n = len(ch)
    if n != len(inc) or n < 3 or overfit.sd(ch) <= 0 or overfit.sd(inc) <= 0:
        return None
    a, b = overfit.sharpe(ch), overfit.sharpe(inc)
    ma, mb = overfit.mean(ch), overfit.mean(inc)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ch, inc)) / (n - 1)
    r = cov / (overfit.sd(ch) * overfit.sd(inc))
    Vv = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
    if Vv <= 1e-12:
        return {"undefined": f"V = {Vv:.3g}: the paired SE is 0 (series perfectly correlated)", "passed": False}
    z = (a - b) / math.sqrt(Vv / n)
    p = 1 - V.ND.cdf(z)
    return {"statistic": z, "p_value": p, "n": n, "m": m, "passed": p < alpha / m}


def py_scaled(ch, inc):
    k = overfit.sd(inc) / overfit.sd(ch)
    d = [k * x - y for x, y in zip(ch, inc)]
    return overfit.mean(d) / (overfit.sd(d) / math.sqrt(len(d)))


# 1-3: moments-based tests against plain Python, and V0's limb 4 rebuilt from moments against fast_pass
eq = C.gen_equity(rng, 4, 4, 300, [0.7, 0.7, 1.5, 0.0], 0.9)
mo = V.moments(eq)
zm = V.memmel_z(mo)
ts, df = V.scaled_t(mo)
maxdz = maxdt = 0.0
agree = tot = 0
for p in range(4):
    for t in (3, 10, 59, 120, 250, 298):
        R = eq[p, :, 1:t + 1] / eq[p, :, :t] - 1
        for j in range(1, 4):
            ref = py_paired(list(R[j]), list(R[0]))
            maxdz = max(maxdz, abs(ref["statistic"] - zm[p, j - 1, t - 1]))
            maxdt = max(maxdt, abs(py_scaled(list(R[j]), list(R[0])) - ts[p, j - 1, t - 1]))
            for m in (1, 39, 168):
                tot += 1
                agree += (zm[p, j - 1, t - 1] > V.zcrit(0.05 / m)) == py_paired(list(R[j]), list(R[0]), m)["passed"]
out["memmel_vs_python"] = {"max_abs_z_diff": maxdz, "pass_agree": f"{agree}/{tot}"}
out["scaled_t_vs_python"] = {"max_abs_t_diff": maxdt}
for N in (4, 168):
    fp = C.fast_pass(eq, N)[0]
    mine = V._wrap(V.dsr_ok(mo, np.var(mo["SR"], axis=1, ddof=1)[:, None, :], N), mo, True)
    out[f"V0_rebuilt_vs_fast_pass_N{N}"] = int((fp != mine).sum())

# spec-21 A1 cases on made-up series
base = list(rng.normal(0.0004, 0.01, 250))
try:
    out["A1_identical"] = py_paired(base, base)
    out["A1_times_1.5_plus_tiny_noise"] = py_paired([1.5 * x + 1e-7 * v for x, v in zip(base, rng.standard_normal(250))], base)
except (ZeroDivisionError, ValueError) as e:
    out["A1_identical"] = f"closed form fails ({e}): V = 0 up to rounding, statistic 0/0; spec A1 wants statistic 0 and no pass"
out["A1_times_1.5"] = py_paired([1.5 * x for x in base], base)
out["A1_added_drift"] = py_paired([x + 0.002 for x in base], base)["passed"]

# t quantile approximation against bisection on the exact t cdf (regularised incomplete beta)
def betainc(a, b, x, it=300):
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x > (a + 1) / (a + b + 2):
        return 1 - betainc(b, a, 1 - x)
    f, c, d = 1.0, 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / d
    f = d
    for m in range(1, it):
        for k in (0, 1):
            if k == 0:
                num = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
            else:
                num = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
            d = 1 + num * d; d = 1 / d if d else 1e30
            c = 1 + num / c
            f *= d * c
    return math.exp(lbeta) * f / a


def t_sf(t, v):
    return 0.5 * betainc(v / 2, 0.5, v / (v + t * t))


worst = 0.0
for v in (58, 118, 248, 498):
    for a in (0.05, 0.05 / 5, 0.05 / 39, 0.05 / 168):
        lo, hi = 0.0, 20.0
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if t_sf(mid, v) > a else (lo, mid)
        worst = max(worst, abs(lo - float(V.t_crit(a, v))))
out["t_crit_max_abs_err"] = worst

# OBF boundaries and a Monte Carlo check of their size
obf = {}
for m in (1, 5, 20, 168):
    b = V.obf_bounds(0.05 / m)
    z = rng.standard_normal((2_000_000, 4))
    nn = np.array([s - 1 for s in V.LOOKS], float)
    W = np.cumsum(z * np.sqrt(np.diff(np.r_[0, nn])), 1) / np.sqrt(nn)
    b["mc_size"] = float((W > np.array(b["z_bounds"])).any(1).mean())
    b["alpha"] = 0.05 / m
    obf[m] = b
out["obf"] = obf

# S3-A option (a): the Sharpe a challenger needs, against spec 24's quoted figures
def need(N, T):
    var = 1 / (T - 1)
    em = math.sqrt(var) * V.emax_coef(N)[()]
    lo, hi = 0.0, 3.0
    for _ in range(100):
        sr = (lo + hi) / 2
        if overfit.dsr(sr, var, N, T, 0.0, 3.0) >= 0.95:
            hi = sr
        else:
            lo = sr
    return round(hi * math.sqrt(252), 2)


out["option_a_needed_sharpe"] = {
    "quoted_spec24": {"N=154": [9.2, 4.4, 3.1], "Neff=11": [6.9, 3.3, 2.3]},
    "T=sessions-1 returns": {f"N={N}": [need(N, s - 1) for s in (60, 250, 500)] for N in (154, 11, 168)},
    "T=sessions returns": {f"N={N}": [need(N, s) for s in (60, 250, 500)] for N in (154, 11, 168)}}
# option (a) through the real overfit.dsr on one series
R = list(rng.normal(0.003, 0.0094, 249))
trials = [R, list(rng.normal(0.0, 0.0094, 249))]
srs = [overfit.sharpe(r) for r in trials]
var_a = max(overfit.sd(srs) ** 2, 1 / (len(R) - 1))
sk, ku = overfit.skew_kurt(R)
real = overfit.dsr(overfit.sharpe(R), var_a, 168, len(R), sk, ku)
eq1 = np.round(2000 * np.cumprod(np.r_[1, 1 + np.array(trials[1])])[None, :], 2)
out["option_a_real_dsr_example"] = round(real, 6)
json.dump(out, open(os.path.join(HERE, "check.json"), "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
