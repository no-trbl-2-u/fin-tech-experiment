"""Check: first-change rates of B0, B1, F1-F4 from eng.simulate equal A's round-1 figures on A's own paths
(same seeds, same batch split, same generator). PYTHONPATH=<repo root> python check.py [paths]"""
import json, os, sys, time
import numpy as np
import eng
lib = eng.lib
HERE = eng.HERE
A = eng.A
PATHS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
MAP = {"B0": "B0|N=K+1", "B1": "B1|m=K", "F1b": "B2|H=504|m=K", "F2b": "B5|tau=1.0|m=K",
       "F3b": "B7b|B2 H=504|d=0.2|m=K", "F4b": "B4|L=504|m=K"}
res_null = {(r["seed"], r["design"]): r for r in json.load(open(os.path.join(A, "res_null.json")))["rows"]}
res_pow = {(r["seed"], r["design"]): r for r in json.load(open(os.path.join(A, "res_power.json")))["rows"]}
cells = [("null", 1003, 0.0, 1, 0.9), ("null", 1014, 0.7, 1, 0.5), ("null", 1019, 0.7, 5, 0.9),
         ("power", 2000, None, 1, 0.9)]
# power cell 2.0 vs 0.7, K=1, rho 0.9: find its seed as A's run.py did
sys.path.insert(0, A)
import run as AR  # noqa  (A's cell list; importing runs nothing but loads bounds)
pc = [c for c in AR.power_cells() if c[1:] == (2.0, 0.7, 1, 0.9)][0]
cells[3] = ("power", pc[0], None, 1, 0.9)
designs = [d for d in eng.front_designs() if d.name in MAP]
out = []
t0 = time.time()
for kind, seed, S, K, rho in cells:
    M = K + 1
    if kind == "null":
        T0, T, srs, batch, hs = 500, 1000, [S] * M, max(20, 2000 // M), (250, 500, 1000)
    else:
        T0, T, srs, batch, hs = 1260, 1260, [0.7] * K + [2.0], max(20, 600 // M), (250, 500, 1000)
        T0 = T = 2520
    rng = np.random.default_rng(seed); rng2 = np.random.default_rng(seed + AR.EXT)
    first = {d.name: [] for d in designs}
    left = batch   # one full batch of A's split, so the draws are A's paths exactly
    while left:
        P = min(batch, left)
        eq = lib.gen_paths(rng, rng2, P, M, T0, T, srs, rho)
        eq = eq[:, :, :1001]   # first change is decided by session 1000 at the latest here
        b0 = eng.b0_mats(eq, K + 1)
        inf = eng.simulate(eq, designs, np.full(eq.shape[2] + 1, K), b0=b0, stop_first=True)
        for nm, a in inf.items():
            ch = (a[:, 1:] != 0)
            f = np.where(ch.any(1), ch.argmax(1) + 1, np.inf)
            first[nm].append(f)
        left -= P
    raw = np.load(os.path.join(A, "raw", f"{kind}_normal_{seed}.npz"))
    for nm in first:
        f = np.concatenate(first[nm])
        ra = raw[MAP[nm]]
        ra = ra[:len(f)] if kind == "null" else ra[:len(f), 0]
        ra = np.where(ra <= 1000, ra, np.inf)
        same = float(np.mean((f == ra)))
        for h in hs:
            mine = float(np.mean(f <= h))
            theirs = float(np.mean(ra <= h))
            out.append({"cell": [kind, seed, S, K, rho], "paths": len(f), "design": nm, "A_label": MAP[nm], "by": h,
                        "r2": round(mine, 4), "round1_same_paths": round(theirs, 4), "gap": round(mine - theirs, 4),
                        "per_path_first_session_agree": round(same, 4)})
    print(kind, seed, f"{time.time()-t0:.0f}s", flush=True)
gap = max(abs(r["gap"]) for r in out)
json.dump({"paths": PATHS, "rows": out, "largest_gap": gap, "seconds": round(time.time() - t0)},
          open(os.path.join(HERE, "check.json"), "w"), indent=1)
print("largest gap", gap)
for r in out:
    if abs(r["gap"]) > 0 or r["per_path_first_session_agree"] < 1: print(r)
