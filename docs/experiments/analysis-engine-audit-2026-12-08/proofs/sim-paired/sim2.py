"""SIM2: the proposed paired test (open plot, spec 21, not on main) and the S3-A options, simulated.
Synthetic returns only. Same data-generating process, cells, seeds and batch sizes as the SIM section's
Opus harness (docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-opus/sim.py), imported by path.

PYTHONPATH=. python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/sim2.py [null|power|sweep]   (from any directory)
-> sim2_<part>.json beside this file. SIM_PATHS sets paths per cell (default 2000). SIM_PROCS workers (4).

Seeds: null cells 1001..1024 (as the SIM section) + 8001, 8002 (rho 0.999 near-clone cells, new);
power cells 2000+k as the SIM section where it had the cell, 2101.. for 2.0 vs 0.7 (new);
sweep 3000+k as the SIM section, 6000+k for extra grid points (new).
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import variants as V  # noqa: E402

C = V.C
PATHS = int(os.environ.get("SIM_PATHS", 2000))
OBF = {m: V.obf_bounds(0.05 / m) for m in (1, 5, 20, 168)}


def run_cell(seed, M, T, srs, rho, batch, dist="normal"):
    """{variant: first-day array (PATHS, K)}; same rng stream and batch split as sim-opus/sim.py run()."""
    rng = np.random.default_rng(seed)
    K = M - 1
    res = {}
    left = PATHS
    while left:
        P = min(batch, left)
        eq = C.gen_equity(rng, P, M, T, srs, rho, dist)
        for lab, pm in V.all_variants(eq, K, rho, K + 1, obf=OBF).items():
            res.setdefault(lab, []).append(C.first_day(pm))
        left -= P
    return {k: np.concatenate(v) for k, v in res.items()}


def qday(first, q):
    s = np.sort(first)
    v = s[int(math.ceil(q * len(s))) - 1]
    return None if not np.isfinite(v) else int(v)


# ---------------- table 1 ----------------
def null_cells():
    cells, k = [], 0
    for S in (0.0, 0.7):
        for K in (1, 5, 20):
            for rho in (0.0, 0.5, 0.9, 0.99):
                k += 1
                cells.append((1000 + k, S, K, rho))
    cells += [(8001, 0.7, 1, 0.999), (8002, 0.7, 5, 0.999)]
    return cells


def null_job(c):
    seed, S, K, rho = c
    t0 = time.time()
    fr = run_cell(seed, K + 1, 500, [S] * (K + 1), rho, max(20, 2000 // (K + 1)))
    rows = []
    for lab, f in fr.items():
        a = f.min(axis=1)
        rows.append({"variant": lab, "true_sharpe_all": S, "K": K, "rho": rho, "seed": seed, "paths": PATHS,
                     **{f"P_change_by_{h}": round(float(np.mean(a <= h)), 4) for h in (60, 120, 250, 500)}})
    print("null", c, f"{time.time() - t0:.0f}s", flush=True)
    return rows


# ---------------- table 2 ----------------
def power_cells():
    opus, k = {}, 0
    for cand in (0.5, 1.0):
        for inc in (0.0, 0.7):
            for K in (1, 5):
                for rho in (0.0, 0.5, 0.9):
                    k += 1
                    opus[(cand, inc, K, rho)] = 2000 + k
    cells, j = [], 100
    for cand, inc in ((0.5, 0.0), (1.0, 0.0), (1.0, 0.7), (2.0, 0.7), (0.5, 0.7)):
        for K in (1, 5):
            for rho in (0.5, 0.9):
                if (cand, inc, K, rho) in opus:
                    seed = opus[(cand, inc, K, rho)]
                else:
                    j += 1
                    seed = 2000 + j
                cells.append((seed, cand, inc, K, rho))
    return cells


def power_job(c, T=2520, dist="normal"):
    seed, cand, inc, K, rho = c
    t0 = time.time()
    srs = [inc] * K + [cand]
    fr = run_cell(seed, K + 1, T, srs, rho, max(20, 600 // (K + 1)), dist)
    rows = []
    for lab, f in fr.items():
        fe = f[:, -1]
        fn = f[:, :-1].min(axis=1) if K > 1 else np.full(len(fe), np.inf)
        row = {"variant": lab, "dist": dist, "cand_sharpe": cand, "inc_sharpe": inc, "K": K, "rho": rho,
               "seed": seed, "paths": PATHS, "horizon": T,
               "edge_sessions_50pct": qday(fe, 0.5), "edge_sessions_80pct": qday(fe, 0.8)}
        for h in (60, 250, 500):
            row[f"P_edge_by_{h}"] = round(float(np.mean(fe <= h)), 4)
            row[f"P_noedge_any_by_{h}"] = round(float(np.mean(fn <= h)), 4)
            first = np.minimum(fe, fn)
            row[f"P_first_change_is_edge_by_{h}"] = round(float(np.mean((first <= h) & (fe <= fn))), 4)
            row[f"P_first_change_is_noedge_by_{h}"] = round(float(np.mean((first <= h) & (fn < fe))), 4)
        rows.append(row)
    print("power", c, f"{time.time() - t0:.0f}s", flush=True)
    return rows


# ---------------- table 4 ----------------
def sweep_cells():
    cells, k = [], 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0):
                k += 1
                cells.append((3000 + k, inc, rho, adv))
    k = 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.25, 0.75, 1.25):
                k += 1
                cells.append((6000 + k, inc, rho, adv))
    return cells


def sweep_job(c):
    seed, inc, rho, adv = c
    fr = run_cell(seed, 2, 252, [inc, inc + adv], rho, 1000)
    return [{"variant": lab, "inc_sharpe": inc, "rho": rho, "advantage": adv, "seed": seed, "paths": PATHS,
             "P_pass_by_252": round(float(np.mean(f[:, 0] <= 252)), 4),
             "P_pass_by_126": round(float(np.mean(f[:, 0] <= 126)), 4)} for lab, f in fr.items()]


if __name__ == "__main__":
    part = sys.argv[1]
    t0 = time.time()
    jobs = {"null": (null_job, null_cells), "power": (power_job, power_cells), "sweep": (sweep_job, sweep_cells)}
    fn, cells = jobs[part]
    cl = cells()
    if part == "power":            # longest first
        cl = sorted(cl, key=lambda c: -c[3])
    if part == "null":
        cl = sorted(cl, key=lambda c: -c[2])
    with Pool(int(os.environ.get("SIM_PROCS", 4))) as pool:
        rows = [r for rs in pool.imap_unordered(fn, cl) for r in rs]
    out = {"part": part, "paths": PATHS, "obf_bounds": {str(k): v for k, v in OBF.items()},
           "q_unlike": V.Q_UNLIKE, "rows": rows, "seconds": round(time.time() - t0)}
    json.dump(out, open(os.path.join(HERE, f"sim2_{part}.json"), "w"), indent=1)
    print("done", part, out["seconds"], flush=True)
