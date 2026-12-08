"""Shared pieces for the evidence-bar simulation (synthetic data only).

Run from anywhere: PYTHONPATH=<repo root> python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-opus/<script>
Outputs go to $SIM_OUT, else the system temp folder.

- Real code used: scripts/loop_decision.py (evidence, main), engine/overfit.py (dsr_of, expected_max_sharpe),
  engine/loop_log.py, engine/trials.py.
- `fast_first_pass` is a numpy re-implementation of loop_decision.evidence() for the first-change case
  (no change logged yet, shadow = rule in force, fragile=False). It exists only for speed; validate.py checks
  it against the real evidence() day by day.
"""
import math
import sys
from datetime import date, timedelta
from statistics import NormalDist

import numpy as np

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))
import loop_decision as ld  # noqa: E402
from engine import overfit  # noqa: E402

ND = NormalDist()
VOL = 0.15                    # annual volatility of every series
DAYS = 252
SD_D = VOL / math.sqrt(DAYS)
CAP = 2000.0                  # forward_sim CAPITAL; curves rounded to cents as forward_sim writes them
Z95 = ND.inv_cdf(ld.DSR_BAR)

INCUMBENT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}   # = forward_sim.SHADOW_RULE


def cand_rule(i):
    """Distinct valid paper rules for candidate i (0-based)."""
    return {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 10 + i}


def sessions(n, start=date(2026, 12, 3)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def emax_coef(n):
    g = overfit.EULER
    return (1 - g) * ND.inv_cdf(1 - 1 / n) + g * ND.inv_cdf(1 - 1 / (n * math.e))


def gen_equity(rng, P, M, T, sr_ann, rho, dist="normal", nu=4, phi=0.1, garch=(0.08, 0.90)):
    """(P, M, T) rounded equity curves. Series 0 = incumbent (= shadow). Every candidate's shock is
    rho * incumbent shock + sqrt(1-rho^2) * own shock (so candidates correlate rho^2 with each other).
    sr_ann: length-M true annualised Sharpe. dist: normal | t | garch | ar."""
    n = T - 1
    if dist == "t":
        s = math.sqrt((nu - 2) / nu)
        z0 = rng.standard_t(nu, size=(P, 1, n)) * s
        e = rng.standard_t(nu, size=(P, M - 1, n)) * s
    else:
        z0 = rng.standard_normal((P, 1, n))
        e = rng.standard_normal((P, M - 1, n))
    z = np.concatenate([z0, rho * z0 + math.sqrt(1 - rho * rho) * e], axis=1)
    if dist == "ar":
        x = np.empty_like(z)
        x[:, :, 0] = z[:, :, 0]
        c = math.sqrt(1 - phi * phi)
        for t in range(1, n):
            x[:, :, t] = phi * x[:, :, t - 1] + c * z[:, :, t]
        z = x
    if dist == "garch":
        a, b = garch
        w = 1 - a - b
        h = np.empty((P, n))
        h[:, 0] = 1.0
        for t in range(1, n):
            h[:, t] = w + a * h[:, t - 1] * z0[:, 0, t - 1] ** 2 + b * h[:, t - 1]
        z = z * np.sqrt(h)[:, None, :]
    mu = np.asarray(sr_ann, float)[None, :, None] / math.sqrt(DAYS) * SD_D
    r = mu + SD_D * z
    eq = np.empty((P, M, T))
    eq[:, :, 0] = CAP
    eq[:, :, 1:] = CAP * np.cumprod(1 + r, axis=2)
    return np.round(eq, 2)


def fast_pass(eq, N):
    """Boolean (P, M-1, T) pass matrix of the six limbs for each candidate (index 1..M-1) on each day
    t = number of curve points (axis index t-1), on the first-change path: no change logged before,
    shadow = series 0, fragile False. Also returns the z of the DSR (Phi(z) = DSR)."""
    P, M, T = eq.shape
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = R[:, :, :1]
    X = R - c
    n = np.arange(1, T, dtype=float)
    S1 = np.cumsum(X, 2); S2 = np.cumsum(X * X, 2); S3 = np.cumsum(X ** 3, 2); S4 = np.cumsum(X ** 4, 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = S1 / n
        var_s = (S2 - S1 * mx) / (n - 1)
        sd = np.sqrt(np.maximum(var_s, 0))
        mean = mx + c
        SR = np.where(sd > 0, mean / sd, 0.0)
        m2 = S2 / n - mx ** 2
        m3 = S3 / n - 3 * mx * S2 / n + 2 * mx ** 3
        m4 = S4 / n - 4 * mx * S3 / n + 6 * mx ** 2 * S2 / n - 3 * mx ** 4
        sk = m3 / m2 ** 1.5
        ku = m4 / m2 ** 2
        vSR = np.var(SR, axis=1, ddof=1)                    # sd(srs)**2 over every rule of the file
        emax = np.sqrt(vSR) * emax_coef(N)
        den = 1 - sk * SR + (ku - 1) / 4 * SR ** 2
        z = (SR - emax[:, None, :]) * np.sqrt(n - 1) / np.sqrt(den)
    dsr_ok = (n >= 3) & (sd > 1e-15) & (den > 0) & (z >= Z95)
    cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    shadow_ok = cum[:, 1:, :] > cum[:, :1, :]
    pts = n + 1
    ok = dsr_ok[:, 1:, :] & shadow_ok & (pts >= ld.MIN_CHALLENGER_SESSIONS) & (pts >= ld.MIN_DWELL)
    out = np.zeros((P, M - 1, T), bool)
    out[:, :, 1:] = ok
    zz = np.full((P, M - 1, T), np.nan)
    zz[:, :, 1:] = np.where(dsr_ok[:, 1:, :] | ((n >= 3) & (sd > 1e-15) & (den > 0))[:, 1:, :], z[:, 1:, :], np.nan)
    return out, zz


def first_day(passmat):
    """(P, M-1, T) -> first session count (1-based curve points) at which each candidate passes; inf if never."""
    anyp = passmat.any(axis=2)
    idx = passmat.argmax(axis=2).astype(float) + 1
    idx[~anyp] = np.inf
    return idx


def fdoc_for(eq_path, t, days):
    """A forward file dict as forward_sim writes it (the keys evidence() reads), first t curve points."""
    M = eq_path.shape[0]
    ds = days[:t]
    res = []
    for i in range(M):
        rule = INCUMBENT if i == 0 else cand_rule(i - 1)
        res.append({"rule": rule, "current": i == 0, "fragile": False,
                    "curve": [[d, float(eq_path[i, k])] for k, d in enumerate(ds)]})
    return {"forward_start": ds[0], "last_date": ds[-1], "days": t, "benchmark": "SPY",
            "benchmark_curve": [[d, float(eq_path[0, k])] for k, d in enumerate(ds)], "results": res,
            "shadow": {"rule": INCUMBENT, "curve": [[d, float(eq_path[0, k])] for k, d in enumerate(ds)]}}


def real_pass(eq_path, t, i, N, days):
    """The real loop_decision.evidence() for candidate i (1-based series index) on day t."""
    fd = fdoc_for(eq_path, t, days)
    ev = ld.evidence([], INCUMBENT, cand_rule(i - 1), fd, {"n": N, "effective": N})
    return ev
