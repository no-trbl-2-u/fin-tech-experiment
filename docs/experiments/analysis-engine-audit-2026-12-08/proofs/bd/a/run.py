"""Bar design search: Monte Carlo runs. Synthetic returns only.

PYTHONPATH=<repo root> python run.py <part> [procs]
parts: null (Table 1), power (Tables 2, 3), sweep (Table 4), robust (Table 5)
Writes raw/<part>_<cell>.npz (first passing session per path, challenger and design) and res_<part>.json.
SIM_PATHS sets paths per cell (default 2000). At most 2 processes.

Seeds. The first T0 sessions of every cell SIM or SIM2 had use that cell's seed and batch split, so those
sessions are the SIM/SIM2 paths exactly; later sessions come from a second generator seeded seed + 500000.
  null:  1001..1024 (SIM), 8001, 8002 (SIM2 rho 0.999); T0 = 500, T = 1000
  power: SIM2 power seeds (2001.., 2101..); T0 = T = 2520
  sweep: SIM 3001..3060 and SIM2 6001..6018 where they had the point; new 9101.. otherwise; T0 = 252, T = 1260
  robust: new 9501..
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

import lib

PATHS = int(os.environ.get("SIM_PATHS", 2000))
HERE = lib.HERE
RAW = os.path.join(HERE, "raw")
EXT = 500000
BNDS = lib.load_bounds()


def run_cell(seed, M, T0, T, srs, rho, batch, dist="normal", phi=0.1, paths=None):
    paths = paths or PATHS
    rng = np.random.default_rng(seed)
    rng2 = np.random.default_rng(seed + EXT)
    res = {}
    left = paths
    while left:
        P = min(batch, left)
        eq = lib.gen_paths(rng, rng2, P, M, T0, T, srs, rho, dist, phi)
        for lab, f in lib.run_designs(eq, BNDS).items():
            res.setdefault(lab, []).append(f)
        left -= P
    return {k: np.concatenate(v) for k, v in res.items()}


def qday(first, q):
    s = np.sort(first)
    v = s[int(math.ceil(q * len(s))) - 1]
    return None if not np.isfinite(v) else int(v)


# ---------------- null (Table 1) ----------------
def null_cells():
    cells, k = [], 0
    for S in (0.0, 0.7):
        for K in (1, 5, 20):
            for rho in (0.0, 0.5, 0.9, 0.99):
                k += 1
                cells.append((1000 + k, S, K, rho))
    cells += [(8001, 0.7, 1, 0.999), (8002, 0.7, 5, 0.999)]
    return cells


HN = (60, 120, 250, 500, 1000)


def null_job(c, T=1000, dist="normal", phi=0.1, paths=None):
    seed, S, K, rho = c
    t0 = time.time()
    fr = run_cell(seed, K + 1, 500, T, [S] * (K + 1), rho, max(20, 2000 // (K + 1)), dist, phi, paths)
    tag = f"null_{dist}{'' if dist != 'ar' else phi}_{seed}"
    np.savez_compressed(os.path.join(RAW, tag + ".npz"), **{k: v.min(axis=1).astype(np.float32) for k, v in fr.items()})
    rows = []
    for lab, f in fr.items():
        a = f.min(axis=1)
        rows.append({"design": lab, "dist": dist, "phi": phi if dist == "ar" else None, "S": S, "K": K, "rho": rho,
                     "seed": seed, "ext_seed": seed + EXT, "paths": len(a),
                     **{f"P_by_{h}": round(float(np.mean(a <= h)), 4) for h in HN if h <= T}})
    print("null", c, dist, f"{time.time() - t0:.0f}s", flush=True)
    return rows


# ---------------- power (Tables 2, 3) ----------------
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
    cells.append((1200, 1.2, 0.7, 1, 0.5))   # brief's 1.2 vs 0.7 cells: new seeds 1200-1203
    cells.append((1201, 1.2, 0.7, 1, 0.9))
    cells.append((1202, 1.2, 0.7, 5, 0.5))
    cells.append((1203, 1.2, 0.7, 5, 0.9))
    return cells


HP = (250, 500, 1000)


def power_job(c, T=2520, dist="normal", phi=0.1, paths=None):
    seed, cand, inc, K, rho = c
    t0 = time.time()
    srs = [inc] * K + [cand]
    fr = run_cell(seed, K + 1, T, T, srs, rho, max(20, 600 // (K + 1)), dist, phi, paths)
    tag = f"power_{dist}{'' if dist != 'ar' else phi}_{seed}"
    store = {}
    rows = []
    for lab, f in fr.items():
        fe = f[:, -1]
        fn = f[:, :-1].min(axis=1) if K > 1 else np.full(len(fe), np.inf)
        store[lab] = np.stack([fe, fn], 1).astype(np.float32)
        row = {"design": lab, "dist": dist, "phi": phi if dist == "ar" else None, "cand": cand, "inc": inc, "K": K,
               "rho": rho, "seed": seed, "paths": len(fe), "horizon": T,
               "s50": qday(fe, 0.5), "s80": qday(fe, 0.8)}
        for h in HP:
            first = np.minimum(fe, fn)
            row[f"P_edge_by_{h}"] = round(float(np.mean(fe <= h)), 4)
            row[f"P_noedge_by_{h}"] = round(float(np.mean(fn <= h)), 4)
            row[f"P_first_edge_by_{h}"] = round(float(np.mean((first <= h) & (fe <= fn))), 4)
            row[f"P_first_noedge_by_{h}"] = round(float(np.mean((first <= h) & (fn < fe))), 4)
        rows.append(row)
    np.savez_compressed(os.path.join(RAW, tag + ".npz"), **store)
    print("power", c, dist, f"{time.time() - t0:.0f}s", flush=True)
    return rows


# ---------------- sweep (Table 4) ----------------
LEADS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0)


def sweep_cells():
    sim, k = {}, 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0):
                k += 1
                sim[(inc, rho, adv)] = 3000 + k
    k = 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.25, 0.75, 1.25):
                k += 1
                sim[(inc, rho, adv)] = 6000 + k
    cells, j = [], 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in LEADS:
                if (inc, rho, adv) in sim:
                    seed = sim[(inc, rho, adv)]
                else:
                    j += 1
                    seed = 9100 + j
                cells.append((seed, inc, rho, adv))
    return cells


HS = (126, 252, 504, 1260)


def sweep_job(c, T=1260):
    seed, inc, rho, adv = c
    t0 = time.time()
    fr = run_cell(seed, 2, 252, T, [inc, inc + adv], rho, 1000)
    np.savez_compressed(os.path.join(RAW, f"sweep_{seed}.npz"), **{k: v[:, 0].astype(np.float32) for k, v in fr.items()})
    rows = [{"design": lab, "inc": inc, "rho": rho, "lead": adv, "seed": seed, "paths": len(f),
             **{f"P_by_{h}": round(float(np.mean(f[:, 0] <= h)), 4) for h in HS}} for lab, f in fr.items()]
    print("sweep", c, f"{time.time() - t0:.0f}s", flush=True)
    return rows


# ---------------- robust (Table 5) ----------------
def robust_jobs():
    jobs, s = [], 9500
    for dist, phi in (("normal", 0.1), ("t", 0.1), ("garch", 0.1), ("ar", 0.1), ("ar", -0.1)):
        s += 1
        jobs.append(("null", (s, 0.0, 20, 0.99), dist, phi))
        s += 1
        jobs.append(("power", (s, 1.0, 0.7, 1, 0.9), dist, phi))
    return jobs


def robust_job(j):
    kind, c, dist, phi = j
    if kind == "null":
        return [dict(r, kind="null") for r in null_job(c, 1000, dist, phi, paths=1000)]
    return [dict(r, kind="power") for r in power_job(c, 2520, dist, phi, paths=1000)]


if __name__ == "__main__":
    part = sys.argv[1]
    procs = min(2, int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    t0 = time.time()
    if part == "null":
        cl = sorted(null_cells(), key=lambda c: -c[2]); fn = null_job
    elif part == "power":
        cl = sorted(power_cells(), key=lambda c: -c[3]); fn = power_job
    elif part == "sweep":
        cl = sweep_cells(); fn = sweep_job
    elif part == "robust":
        cl = robust_jobs(); fn = robust_job
    with Pool(procs) as pool:
        rows = [r for rs in pool.imap_unordered(fn, cl) for r in rs]
    out = {"part": part, "paths": PATHS if part != "robust" else 1000, "rows": rows, "seconds": round(time.time() - t0)}
    json.dump(out, open(os.path.join(HERE, f"res_{part}.json"), "w"), indent=1)
    print("done", part, out["seconds"], flush=True)
