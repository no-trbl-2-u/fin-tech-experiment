"""Item 2: a registry that grows. Synthetic returns only.
PYTHONPATH=<repo root> python run2.py <a|b>  -> res2_<a|b>.json
Start with K = 5; one no-edge challenger joins every 20 sessions (sessions 20, 40, ..., 1100) up to 60.
Every rule at Sharpe 0.7, each correlated 0.9 with the day-one rule in force (series 0) (harness structure).
Scoring (a): back-filled, every curve from session 1 (the code today, P1-B); (b): a rule scored only from the
session it joins (its curve, limb 1 and its paired data start there).
m: (i) 5 fixed; (ii) the number of challengers at the look; (iii) 168.
B0: N = m + 1 for (i) and (ii), 168 for (iii); spread over the rules in the file at t. Under (b) only the six
day-one rules have a spread (the code spreads over rules of the same length), so later rules never pass B0.
Seed 12101 (same paths for every combination); 1,000 paths; batches of 100."""
import json, os, sys, time
import numpy as np
import eng
sc = sys.argv[1]
PATHS, T, M, B = int(os.environ.get("R2_PATHS", 1000)), 1260, 61, 100
avail = np.array([1] * 6 + [20 * (j - 5) for j in range(6, M)])
start = np.ones(M, int) if sc == "a" else avail.copy()
ts = np.arange(T + 1)
nchal = np.array([max((avail <= max(t, 1)).sum() - 1, 1) for t in ts])
MREAD = {"i": np.full(T + 1, 5), "ii": nchal, "iii": np.full(T + 1, 168)}
designs = eng.front_designs()
rng = np.random.default_rng(12101)
acc = {(r, d.name): [] for r in MREAD for d in designs}
t0 = time.time()
left = PATHS
while left:
    P = min(B, left)
    eq = eng.C.gen_equity(rng, P, M, T, [0.7] * M, 0.9)
    for r, m_t in MREAD.items():
        Nf = (lambda t, m_t=m_t: int(m_t[t]) + 1) if r != "iii" else (lambda t: 168)
        b0 = eng.b0_growing_fast(eq, avail, Nf, prefix_only=6 if sc == "b" else None)
        inf = eng.simulate(eq, designs, m_t, start=start, avail=avail, b0=b0)
        for nm, a in inf.items():
            a = a[:, 1:]
            ch = np.zeros(a.shape, bool); ch[:, 1:] = a[:, 1:] != a[:, :-1]
            acc[(r, nm)].append(ch)
    left -= P
    print(sc, PATHS - left, f"{time.time()-t0:.0f}s", flush=True)
rows = []
for (r, nm), parts in acc.items():
    ch = np.concatenate(parts)
    row = {"scoring": sc, "m_reading": r, "design": nm, "paths": len(ch), "seed": 12101}
    for h in (500, 1260):
        n = ch[:, :h].sum(1)
        row[f"any_by_{h}"] = round(float(np.mean(n >= 1)), 4)
        row[f"mean_changes_by_{h}"] = round(float(n.mean()), 4)
    rows.append(row)
json.dump({"rows": rows, "seconds": round(time.time() - t0)}, open(os.path.join(eng.HERE, f"res2_{sc}.json"), "w"), indent=1)
print("done", round(time.time() - t0))
