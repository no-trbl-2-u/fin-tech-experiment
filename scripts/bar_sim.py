"""A seeded simulation of the daily loop's evidence bar as coded (plan/25, chunks 25.4 and 25.5; D50 to D53).

It measures the bar in `scripts/loop_decision.py` (ADR-0036) and changes nothing: no threshold, no limb, no rule.

  python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run ci
  python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run full --paths 20000

What is here:
- a seeded generator of synthetic forward curves: Gaussian daily returns at 15% yearly volatility, every rule
  correlated with every other through one common factor, equity from $2,000 rounded to cents (as forward_sim);
- `vec_pass`, a numpy copy of `loop_decision.evidence` for the first change (no change logged, the never-change
  shadow is the rule in force, no fragile mark), which gives the pass of every (path, candidate, session) point
  at once. `tests/test_bar_sim.py` shows it equal to the real function point by point, so an edit to the bar
  breaks the test and the copy cannot drift silently;
- `real_evidence`, the real function on the same curves, for the pins that must go through it;
- the cells, bounds and run of chunk 25.5.

A session is a curve point: session t means the forward file holds t curve points (t - 1 daily returns). The
loop passes on session t when ANY candidate passes the six limbs on it (it may re-run with another --after after
a refusal). Raw output goes under results/analysis-bar-sim-<date>/, never a top-level results/NNNN-*.json, so
`engine.trials.from_results_dir` does not count it into N (D53). Synthetic returns only: no file under data/, no
network, nothing from the holdout. Standard library and numpy.
"""
import argparse
import json
import math
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import loop_decision as ld  # noqa: E402
from engine import overfit  # noqa: E402

ND = NormalDist()
SEED = 20261208                  # the CI seed (D51)
VOL_YR = 0.15                    # yearly volatility of every rule
DAYS = 252                       # trading days in the yearly figures
CAPITAL = 2000.0                 # forward_sim's starting slice
BATCH = 250                      # paths drawn at a time; part of the seeded stream, so never changed quietly
NEVER = 10 ** 9                  # "no pass on any session"

# The bar's numbers are read from the real module, never copied.
DSR_BAR = ld.DSR_BAR
MIN_SESSIONS = ld.MIN_CHALLENGER_SESSIONS
MIN_DWELL = ld.MIN_DWELL

INCUMBENT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}   # the rule in force = the shadow


def cand_rule(i):
    """The i-th candidate's rule (0-based): distinct valid paper rules, so each has its own curve."""
    return {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 10 + i}


def sessions(n, start=date(2026, 12, 3)):
    """`n` weekday dates as ISO strings."""
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def rng_for(name, extra=0, seed=SEED):
    """A generator for a named cell: one seed, one stream per cell name (stable across runs)."""
    return np.random.default_rng([seed, extra, zlib.crc32(name.encode())])


def gen_equity(rng, paths, sharpes, rho, points):
    """(paths, M, points) equity curves, M = len(sharpes); series 0 is the rule in force.

    Daily return of series i = Sharpe_i / 252 * sd_d + sd_d * (sqrt(rho) * common + sqrt(1 - rho) * own), with
    sd_d = 15% / sqrt(252): every pair has correlation rho. Curves start at $2,000 and are rounded to cents.
    Drawn in batches of BATCH paths, so the stream does not depend on the memory available."""
    m, n = len(sharpes), points - 1
    sd_d = VOL_YR / math.sqrt(DAYS)
    mu = np.asarray(sharpes, float)[None, :, None] * sd_d / math.sqrt(DAYS)
    out, left = [], paths
    while left:
        b = min(BATCH, left)
        common = rng.standard_normal((b, 1, n))
        own = rng.standard_normal((b, m, n))
        z = math.sqrt(rho) * common + math.sqrt(1 - rho) * own
        r = mu + sd_d * z
        eq = np.empty((b, m, points))
        eq[:, :, 0] = CAPITAL
        eq[:, :, 1:] = CAPITAL * np.cumprod(1 + r, axis=2)
        out.append(np.round(eq, 2))
        left -= b
    return np.concatenate(out)


# --- the vectorised copy of loop_decision.evidence (first change) ---------------------------------------------

def _emax_coef(n_trials):
    g = overfit.EULER
    return (1 - g) * ND.inv_cdf(1 - 1 / n_trials) + g * ND.inv_cdf(1 - 1 / (n_trials * math.e))


def _stats(eq):
    """Per (path, rule, n) Sharpe, skew, kurtosis, sd and the spread's variance, n = 1 .. points - 1 returns.
    Cumulative sums of the returns less each series' first return (shift-invariant moments, so no cancellation)."""
    r = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = r[:, :, :1]
    x = r - c
    n = np.arange(1, r.shape[2] + 1, dtype=float)
    s1, s2 = np.cumsum(x, 2), np.cumsum(x * x, 2)
    s3, s4 = np.cumsum(x ** 3, 2), np.cumsum(x ** 4, 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = s1 / n
        sd = np.sqrt(np.maximum((s2 - s1 * mx) / (n - 1), 0.0))
        sr = np.where(sd > 0, (mx + c) / sd, 0.0)
        m2 = s2 / n - mx ** 2
        m3 = s3 / n - 3 * mx * s2 / n + 2 * mx ** 3
        m4 = s4 / n - 4 * mx * s3 / n + 6 * mx ** 2 * s2 / n - 3 * mx ** 4
        sk, ku = m3 / m2 ** 1.5, m4 / m2 ** 2
        var_sr = np.var(sr, axis=1, ddof=1)               # the spread of the Sharpes of every rule in the file
    return {"n": n, "sd": sd, "sr": sr, "sk": sk, "ku": ku, "var_sr": var_sr}


def vec_pass(eq, ns, bar=None, limbs=False):
    """{N: bool array (paths, K, points + 1)}: the six limbs of the real bar, for candidate j+1 on session t = the
    last axis' index (curve points; 0 and 1 never pass).

    `eq` is (paths, 1 + K, points), series 0 the rule in force and the shadow. Limbs: 1 at least MIN_SESSIONS
    curve points; 2 at least MIN_DWELL forward sessions since the (absent) last change; 3 no change in the last
    20 (none logged); 4 the challenger's Deflated Sharpe at N, the Sharpes of all rules spreading the bar, at
    least `bar` (default the real DSR_BAR); 5 its return over the sessions strictly above the shadow's; 6 the
    fragile mark is False. With limbs=True the result is {N: {"passed", "dsr", "shadow", "gate"}} for tests.

    Where the Deflated Sharpe sits within 1e-9 of the bar in z, the real `NormalDist.cdf` decides."""
    bar = DSR_BAR if bar is None else bar
    paths, m, points = eq.shape
    st = _stats(eq)
    n, sd, sr, sk, ku = st["n"], st["sd"], st["sr"], st["sk"], st["ku"]
    zbar = ND.inv_cdf(bar)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = 1 - sk * sr + (ku - 1) / 4 * sr ** 2
        usable = (n >= 3) & (sd > 0) & (den > 0)
        cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    shadow = cum[:, 1:, :] > cum[:, :1, :]
    gate = np.zeros(points + 1, bool)
    gate[max(MIN_SESSIONS, MIN_DWELL):] = True
    out = {}
    for big_n in ns:
        with np.errstate(divide="ignore", invalid="ignore"):
            emax = np.sqrt(st["var_sr"]) * _emax_coef(big_n)
            z = (sr - emax[:, None, :]) * np.sqrt(n - 1) / np.sqrt(den)
        ok = usable & (z >= zbar)
        near = usable & (np.abs(z - zbar) < 1e-9)
        for idx in zip(*np.nonzero(near)):
            ok[idx] = ND.cdf(float(z[idx])) >= bar
        dsr_ok = ok[:, 1:, :]
        dsr_full = np.zeros((paths, m - 1, points + 1), bool)    # axis t = number of curve points, 0 .. points
        shadow_full = np.zeros_like(dsr_full)
        dsr_full[:, :, 2:] = dsr_ok
        shadow_full[:, :, 2:] = shadow
        passed = dsr_full & shadow_full & gate[None, None, :]
        out[big_n] = {"passed": passed, "dsr": dsr_full, "shadow": shadow_full, "gate": gate} if limbs else passed
    return out


def first_pass(passed):
    """(paths,) first session at which any candidate passes, NEVER if none (the loop changes then)."""
    any_ok = passed.any(axis=1)                                   # (paths, points + 1)
    hit = any_ok.any(axis=1)
    return np.where(hit, any_ok.argmax(axis=1), NEVER)


# --- the real function on the same curves -----------------------------------------------------------------------

def _curves(path_eq):
    dates = sessions(path_eq.shape[1])
    return dates, [[[dates[k], float(path_eq[i, k])] for k in range(path_eq.shape[1])] for i in range(path_eq.shape[0])]


def forward_doc(curves, t):
    """A forward file as forward_sim writes it (the keys evidence() reads), the first `t` points of each curve.
    Series 0 is the rule in force and the shadow; `fragile` is False for every rule."""
    res = [{"rule": INCUMBENT if i == 0 else cand_rule(i - 1), "current": i == 0, "fragile": False,
            "curve": c[:t]} for i, c in enumerate(curves)]
    return {"forward_start": curves[0][0][0], "last_date": curves[0][t - 1][0], "days": t, "benchmark": "SPY",
            "benchmark_curve": curves[0][:t], "results": res, "shadow": {"rule": INCUMBENT, "curve": curves[0][:t]}}


def forward_doc_from_returns(returns, shadow_returns=None):
    """A forward file from lists of daily returns (series 0 the rule in force), curves unrounded."""
    def curve(r, dates):
        eq = CAPITAL * np.concatenate([[1.0], np.cumprod(1 + np.asarray(r, float))])
        return [[d, float(e)] for d, e in zip(dates, eq)]
    dates = sessions(len(returns[0]) + 1)
    curves = [curve(r, dates) for r in returns]
    doc = forward_doc(curves, len(dates))
    if shadow_returns is not None:
        doc["shadow"] = {"rule": INCUMBENT, "curve": curve(shadow_returns, dates)}
    return doc


def real_evidence(path_eq, t, j, n_trials, _cache={}):
    """The real `loop_decision.evidence` for candidate j (1-based) on session t of one path (M, points)."""
    key = id(path_eq)
    if _cache.get("key") != key or _cache.get("arr") is not path_eq:
        _cache.update(key=key, arr=path_eq, built=_curves(path_eq))
    _, curves = _cache["built"]
    return ld.evidence([], INCUMBENT, cand_rule(j - 1), forward_doc(curves, t),
                       {"n": n_trials, "effective": n_trials})
