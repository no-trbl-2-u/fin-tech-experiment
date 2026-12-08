"""Third independent simulation of the ADR-0036 bar, calling the REAL scripts/loop_decision.evidence().

Synthetic Gaussian daily returns (15%/yr vol). Series 0 = rule in force = never-change shadow.
K candidates, every pair at correlation rho (one-factor). First change only; existing = [].
Looks every STEP sessions from 60 to H. Reports cumulative pass share by 250 and 500, and the
single-look pass share at session 250 and 500.
usage: python sim3.py CELL PATHS STEP SEED
"""
import json
import sys
import time

import numpy as np

from scripts.loop_decision import evidence

RULES = [
    {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15},  # rule in force / shadow
    {"symbol": "SPY", "strategy": "buyhold"},
    {"symbol": "QQQ", "strategy": "buyhold"},
    {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15},
    {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26},
    {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 26},
]
VOL_D = 0.15 / np.sqrt(252)

# name: (sharpe of rule in force, [sharpe of each candidate], rho, [N values])
CELLS = {
    "null0_K1_r09": (0.0, [0.0], 0.9, None),
    "null0_K5_r05": (0.0, [0.0] * 5, 0.5, None),
    "null07_K1_r05": (0.7, [0.7], 0.5, None),
    "null07_K5_r09": (0.7, [0.7] * 5, 0.9, None),
    "better10_K1_r05": (0.7, [1.0], 0.5, None),
    "worse05_K1_r05": (0.7, [0.5], 0.5, None),
}


def paths(rng, s0, ss, rho, H):
    k = 1 + len(ss)
    sh = np.array([s0] + ss)
    common = rng.standard_normal((H, 1))
    idio = rng.standard_normal((H, k))
    z = np.sqrt(rho) * common + np.sqrt(1 - rho) * idio
    r = sh / np.sqrt(252) * VOL_D + VOL_D * z
    eq = 2000.0 * np.vstack([np.ones((1, k)), np.cumprod(1 + r, axis=0)])
    return eq  # (H+1, k)


def doc_at(eq, t, dates):
    """Forward file after t sessions: curves of t+1 points."""
    cur = lambda j: [[dates[i], float(eq[i, j])] for i in range(t + 1)]
    res = [{"rule": RULES[j], "curve": cur(j), "fragile": None} for j in range(eq.shape[1])]
    return {"benchmark_curve": cur(0), "results": res, "shadow": {"curve": cur(0)}}


def main():
    cell, P, step, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    s0, ss, rho, _ = CELLS[cell]
    K = len(ss)
    Ns = [K + 1, 168]
    H = 500
    looks = list(range(60, H + 1, step))
    dates = [f"2027-{i:05d}" for i in range(H + 1)]  # sortable strings
    rng = np.random.default_rng([20261208, seed])
    first = {N: [] for N in Ns}        # first passing look (or None)
    single = {N: {250: 0, 500: 0} for N in Ns}
    t0 = time.time()
    for p in range(P):
        eq = paths(rng, s0, ss, rho, H)
        f = {N: None for N in Ns}
        for t in looks:
            d = doc_at(eq, t, dates)
            for N in Ns:
                if f[N] is not None and t not in (250, 500):
                    continue
                ok = False
                for j in range(1, K + 1):
                    ev = evidence([], RULES[0], RULES[j], d, {"n": N, "effective": N})
                    if ev["passed"]:
                        ok = True
                        break
                if ok and f[N] is None:
                    f[N] = t
                if ok and t in (250, 500):
                    single[N][t] += 1
        for N in Ns:
            first[N].append(f[N])
    out = {"cell": cell, "paths": P, "step": step, "seed": seed, "secs": round(time.time() - t0)}
    for N in Ns:
        fs = first[N]
        for h in (120, 250, 500):
            q = sum(1 for x in fs if x is not None and x <= h) / P
            out[f"N{N}_cum{h}"] = [round(100 * q, 1), round(100 * np.sqrt(q * (1 - q) / P), 1)]
        for h in (250, 500):
            q = single[N][h] / P
            out[f"N{N}_single{h}"] = [round(100 * q, 1), round(100 * np.sqrt(q * (1 - q) / P), 1)]
    print(json.dumps(out))


if __name__ == "__main__":
    main()
