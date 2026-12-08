"""Monte Carlo of the ADR-0036 evidence bar as coded (first rule change only), synthetic returns.

PYTHONPATH=<repo root> python sim.py [null|power|sweep|sweep5]  -> sim_<part>.json in $SIM_OUT or the temp folder.
SIM_PATHS sets the paths per cell (default 2000, the figure behind the tables).

Every series: 15% annual vol, daily simple returns, curve from $2,000 rounded to cents (forward_sim).
Series 0 is the rule in force = never-change shadow. The loop is taken to change when ANY candidate
passes all six limbs on a day (the agent may re-run loop_decision.py with another --after after a refusal).
Daily check on every session; result = first session (curve points) at which a change is logged.
Seeds: each cell's seed is listed in the output.
"""
import json
import math
import sys
import time

import numpy as np

from pathlib import Path as _P
import os as _os, tempfile as _tf
HERE = _P(__file__).resolve().parent
ROOT = HERE.parents[4]
OUTDIR = _os.environ.get("SIM_OUT") or _tf.gettempdir()      # outputs go here, never into the checkout
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PATHS = int(_os.environ.get("SIM_PATHS", 2000))
HORIZONS = [20, 60, 120, 250, 500]
OUT = _os.path.join(OUTDIR, "")


def run(seed, M, T, srs, rho, dist, Ns, batch):
    """{N: first-pass array (paths, M-1)} with common random numbers across N."""
    rng = np.random.default_rng(seed)
    res = {N: [] for N in Ns}
    left = PATHS
    while left:
        P = min(batch, left)
        eq = C.gen_equity(rng, P, M, T, srs, rho, dist)
        for N in Ns:
            fp, _ = C.fast_pass(eq, N)
            res[N].append(C.first_day(fp))
        left -= P
    return {N: np.concatenate(v) for N, v in res.items()}


def prob_by(first, hs):
    return {h: float(np.mean(first <= h)) for h in hs}


def quant_day(first, q):
    s = np.sort(first)
    v = s[int(math.ceil(q * len(s))) - 1]
    return None if not np.isfinite(v) else int(v)


def se(p):
    return round(math.sqrt(max(p * (1 - p), 1e-12) / PATHS), 4)


def null_table(dist="normal", cells=None, seed0=1000):
    rows = []
    k = 0
    for S in (0.0, 0.7):
        for K in (1, 5, 20):
            for rho in (0.0, 0.5, 0.9, 0.99):
                k += 1
                if cells is not None and (S, K, rho) not in cells:
                    continue
                seed = seed0 + k
                Ns = sorted({K + 1, 168})
                fr = run(seed, K + 1, 500, [S] * (K + 1), rho, dist, Ns, batch=max(20, 2000 // (K + 1)))
                for N in Ns:
                    f = fr[N].min(axis=1)
                    pb = prob_by(f, HORIZONS)
                    rows.append({"dist": dist, "true_sharpe_all": S, "K": K, "rho": rho,
                                 "N": N, "N_kind": "as coded (K+1, empty registry)" if N == K + 1 else "registry 168",
                                 "seed": seed, "paths": PATHS,
                                 **{f"P_change_by_{h}": round(v, 4) for h, v in pb.items()},
                                 "P_by_63": round(float(np.mean(f <= 63)), 4),
                                 "P_by_126": round(float(np.mean(f <= 126)), 4),
                                 "P_by_252": round(float(np.mean(f <= 252)), 4)})
                print(rows[-1]["dist"], S, K, rho, [(r["N"], r["P_change_by_500"]) for r in rows[-len(Ns):]],
                      flush=True)
    return rows


def power_table(dist="normal", cells=None, seed0=2000, T=2520):
    rows = []
    k = 0
    for cand in (0.5, 1.0):
        for inc in (0.0, 0.7):
            for K in (1, 5):
                for rho in (0.0, 0.5, 0.9):
                    k += 1
                    if cells is not None and (cand, inc, K, rho) not in cells:
                        continue
                    seed = seed0 + k
                    Ns = sorted({K + 1, 168})
                    srs = [inc] + [inc] * (K - 1) + [cand]           # edge candidate is the last series
                    fr = run(seed, K + 1, T, srs, rho, dist, Ns, batch=max(20, 600 // (K + 1)))
                    for N in Ns:
                        f_edge = fr[N][:, -1]
                        f_any = fr[N].min(axis=1)
                        f_null = fr[N][:, :-1].min(axis=1) if K > 1 else np.full(PATHS, np.inf)
                        first_is_edge = f_edge <= f_null                 # tie: edge taken
                        row = {"dist": dist, "cand_sharpe": cand, "inc_sharpe": inc, "advantage": round(cand - inc, 2),
                               "K": K, "rho": rho, "N": N,
                               "N_kind": "as coded (K+1, empty registry)" if N == K + 1 else "registry 168",
                               "seed": seed, "paths": PATHS, "horizon": T,
                               "edge_sessions_50pct": quant_day(f_edge, 0.5),
                               "edge_sessions_80pct": quant_day(f_edge, 0.8)}
                        for h in (60, 63, 126, 250, 252, 500):
                            row[f"P_edge_by_{h}"] = round(float(np.mean(f_edge <= h)), 4)
                            row[f"P_any_by_{h}"] = round(float(np.mean(f_any <= h)), 4)
                            row[f"P_first_change_is_edge_by_{h}"] = round(float(np.mean((f_any <= h) & first_is_edge)), 4)
                        rows.append(row)
                        print(dist, cand, inc, K, rho, N, row["edge_sessions_50pct"], row["edge_sessions_80pct"],
                              row["P_edge_by_250"], flush=True)
    return rows


def detect_sweep(seed0=3000):
    """Smallest true Sharpe advantage with P(pass within 252 sessions) >= 0.8, K=1."""
    rows = []
    k = 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0):
                k += 1
                seed = seed0 + k
                fr = run(seed, 2, 252, [inc, inc + adv], rho, "normal", [2, 168], batch=1000)
                for N in (2, 168):
                    rows.append({"inc_sharpe": inc, "rho": rho, "advantage": adv, "N": N, "seed": seed,
                                 "paths": PATHS, "P_pass_by_252": round(float(np.mean(fr[N][:, 0] <= 252)), 4),
                                 "P_pass_by_126": round(float(np.mean(fr[N][:, 0] <= 126)), 4)})
    print("sweep done", flush=True)
    return rows


if __name__ == "__main__":
    t0 = time.time()
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = {}
    if part in ("all", "null"):
        out["table1_null"] = null_table()
    if part in ("all", "power"):
        out["table2_power"] = power_table()
    if part in ("all", "sweep"):
        out["table5_sweep"] = detect_sweep()
    out["seconds"] = round(time.time() - t0)
    json.dump(out, open(OUT + f"sim_{part}.json", "w"), indent=1)
    print("done", out["seconds"])


def detect_sweep_k5(seed0=3500):
    """As detect_sweep, K=5: four zero-edge candidates at the incumbent's Sharpe plus the edge candidate."""
    rows = []
    k = 0
    for inc in (0.0, 0.7):
        for rho in (0.5, 0.9):
            for adv in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0):
                k += 1
                seed = seed0 + k
                fr = run(seed, 6, 252, [inc] * 5 + [inc + adv], rho, "normal", [6, 168], batch=300)
                for N in (6, 168):
                    rows.append({"K": 5, "inc_sharpe": inc, "rho": rho, "advantage": adv, "N": N, "seed": seed,
                                 "paths": PATHS, "P_edge_pass_by_252": round(float(np.mean(fr[N][:, -1] <= 252)), 4),
                                 "P_edge_pass_by_126": round(float(np.mean(fr[N][:, -1] <= 126)), 4)})
                print("k5", inc, rho, adv, rows[-2]["P_edge_pass_by_252"], rows[-1]["P_edge_pass_by_252"], flush=True)
    return rows


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "sweep5":
    json.dump({"table5_sweep_k5": detect_sweep_k5()}, open(OUT + "sim_sweep5.json", "w"), indent=1)
