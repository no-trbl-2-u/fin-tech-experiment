"""Measure 5 (all designs, one null cell and one power cell per return process). Null: K=5, rho 0.9, shared Sharpe 0.7, T=1000.
Power: 1.0 v 0.7, K=1, rho 0.9, T=1000. Processes: normal, Student t (4 df), GARCH(1,1) (0.08, 0.90), AR(1) phi=+0.1, phi=-0.1. 2000 paths."""
import json, time
import numpy as np
import bdlib as B
PATHS = 2000
recs, seed, t0 = [], 7000, time.time()
for dist, phi in (("normal", 0.1), ("t", 0.1), ("garch", 0.1), ("ar", 0.1), ("ar", -0.1)):
    tag = dist if dist != "ar" else f"ar{phi:+.1f}"
    seed += 1
    K = 5
    fr = B.run_cell(seed, K + 1, 1000, [0.7] * (K + 1), 0.9, max(20, 2000 // (K + 1)), PATHS, dist, phi=phi)
    for lab, f in fr.items():
        d, par = lab.split("|", 1); a = f.min(axis=1)
        for h in (250, 500, 1000):
            recs.append(dict(stage="robust", measure="robust_null", design=d, params=par, cell=dict(process=tag, K=K, rho=0.9, true_sharpe_all=0.7, seed=seed, paths=PATHS, T=1000), horizon=h, metric="P_any_change_by", value=round(float(np.mean(a <= h)), 4)))
    seed += 1
    fr = B.run_cell(seed, 2, 1000, [0.7, 1.0], 0.9, 1000, PATHS, dist, phi=phi)
    for lab, f in fr.items():
        d, par = lab.split("|", 1)
        for h in (250, 500, 1000):
            recs.append(dict(stage="robust", measure="robust_power", design=d, params=par, cell=dict(process=tag, K=1, rho=0.9, cand=1.0, inc=0.7, seed=seed, paths=PATHS, T=1000), horizon=h, metric="P_edge_by", value=round(float(np.mean(f[:, 0] <= h)), 4)))
    print(tag, round(time.time() - t0), flush=True)
    json.dump(recs, open("stage_robust.json", "w"))
