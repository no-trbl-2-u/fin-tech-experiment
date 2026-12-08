"""Items 1 and 4: the whole change process over 1,260 sessions. Synthetic returns only.
PYTHONPATH=<repo root> python run1.py  -> res1.json, raw1_<seed>.npz
No edge: Sharpe 0.7 everywhere, K 5 and 20, corr. 0.5 and 0.9 (seeds 12001-12004).
One edge: K 5 (last series is the edge), 1.2 or 2.0 vs 0.7, corr. 0.5 and 0.9 (seeds 12011-12014).
1,000 paths a cell; batch = max(20, 2000 // (K+1)) paths."""
import json, os, sys, time
import numpy as np
import eng
PATHS, T = int(os.environ.get("R2_PATHS", 1000)), 1260
COST = 0.001 * 2000      # one change = 0.10% of $2,000 (one full turnover at 5 bp a side)
cells = [(12001, 5, 0.5, None), (12002, 5, 0.9, None), (12003, 20, 0.5, None), (12004, 20, 0.9, None),
         (12011, 5, 0.5, 1.2), (12012, 5, 0.9, 1.2), (12013, 5, 0.5, 2.0), (12014, 5, 0.9, 2.0)]
designs = eng.front_designs()
rows = []
t00 = time.time()
for seed, K, rho, edge in cells:
    t0 = time.time()
    M = K + 1
    srs = [0.7] * M if edge is None else [0.7] * K + [edge]
    rng = np.random.default_rng(seed)
    batch = max(20, 2000 // M)
    acc = {d.name: [] for d in designs}
    left = PATHS
    while left:
        P = min(batch, left)
        eq = eng.C.gen_equity(rng, P, M, T, srs, rho)
        b0 = eng.b0_mats(eq, K + 1)
        inf = eng.simulate(eq, designs, np.full(T + 1, K), b0=b0)
        for nm, a in inf.items():
            acc[nm].append(a[:, 1:])          # rule in force after each session 1..T
        left -= P
    store = {}
    for nm, parts in acc.items():
        a = np.concatenate(parts)            # (paths, T)
        store[nm] = a.astype(np.int8)
        ch = np.zeros(a.shape, bool); ch[:, 1:] = a[:, 1:] != a[:, :-1]
        row = {"design": nm, "seed": seed, "K": K, "rho": rho, "edge": edge, "paths": len(a), "T": T}
        for h in (500, 1260):
            n = ch[:, :h].sum(1)
            row[f"mean_changes_by_{h}"] = round(float(n.mean()), 4)
            for j in (0, 1, 2):
                row[f"share_{j}_by_{h}"] = round(float(np.mean(n == j)), 4)
            row[f"share_3plus_by_{h}"] = round(float(np.mean(n >= 3)), 4)
            row[f"share_any_by_{h}"] = round(float(np.mean(n >= 1)), 4)
        n = ch.sum(1)
        row["cost_dollars_per_year"] = round(float(n.mean()) * COST / (T / 252), 4)
        row["cost_pct_per_year"] = round(float(n.mean()) * 0.10 / (T / 252), 5)
        if edge is not None:
            best = K
            row["share_sessions_on_best"] = round(float(np.mean(a == best)), 4)
            row["share_sessions_on_best_by_500"] = round(float(np.mean(a[:, :500] == best)), 4)
            row["share_paths_end_on_best"] = round(float(np.mean(a[:, -1] == best)), 4)
            row["share_paths_end_on_best_at_500"] = round(float(np.mean(a[:, 499] == best)), 4)
            row["share_paths_leave_best_after_reaching"] = round(float(np.mean((a == best).any(1) & (a[:, -1] != best))), 4)
        rows.append(row)
    np.savez_compressed(os.path.join(eng.HERE, f"raw1_{seed}.npz"), **store)
    print(seed, K, rho, edge, f"{time.time()-t0:.0f}s", flush=True)
json.dump({"paths": PATHS, "T": T, "rows": rows, "seconds": round(time.time() - t00)},
          open(os.path.join(eng.HERE, "res1.json"), "w"), indent=1)
print("done", round(time.time() - t00))
