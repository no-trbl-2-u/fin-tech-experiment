"""Measure 1 (no-edge changes) and the B0/B1 reproduction of SIM / SIM2 Table 1.
python3 run_null.py repro   -> stage_repro.json  (T=500, 2000 paths, B0+B1 only, SIM seeds and batch = same rng stream)
python3 run_null.py main    -> stage_null.json   (T=1000, all designs)"""
import json, sys, time
import numpy as np
import bdlib as B

PATHS = 2000
def cells():
    out, k = [], 0
    for S in (0.0, 0.7):
        for K in (1, 5, 20):
            for rho in (0.0, 0.5, 0.9, 0.99):
                k += 1
                out.append((1000 + k, S, K, rho))
    out += [(8001, 0.7, 1, 0.999), (8002, 0.7, 5, 0.999)]
    return out

mode = sys.argv[1]
T = 500 if mode == "repro" else 1000
only = {"B0", "B1"} if mode == "repro" else None
HS = (60, 120, 250, 500) if mode == "repro" else (60, 120, 250, 500, 1000)
recs = []
t00 = time.time()
for seed, S, K, rho in cells():
    t0 = time.time()
    fr = B.run_cell(seed, K + 1, T, [S] * (K + 1), rho, max(20, 2000 // (K + 1)), PATHS, only=only)
    for lab, f in fr.items():
        a = f.min(axis=1)
        d, par = lab.split("|", 1)
        for h in HS:
            recs.append(dict(stage=mode, measure="null", design=d, params=par, cell=dict(true_sharpe_all=S, K=K, rho=rho, seed=seed, paths=PATHS, T=T),
                             horizon=h, metric="P_any_change_by", value=round(float(np.mean(a <= h)), 4)))
    print(seed, S, K, rho, round(time.time() - t0), "s", flush=True)
    json.dump(recs, open(f"stage_{'repro' if mode=='repro' else 'null'}.json", "w"))
print("total", round(time.time() - t00))
