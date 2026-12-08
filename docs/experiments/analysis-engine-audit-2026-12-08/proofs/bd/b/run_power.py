"""Measure 2 (power), T = 2520, 2000 paths per cell. Seeds: SIM/SIM2 seeds where those had the cell (2000+k), 2101-2104 for 2.0 v 0.7 (SIM2),
2201-2204 new for 1.2 v 0.7. Edge challenger is the last series; the K-1 others sit at the rule-in-force's Sharpe."""
import json, sys, time
import numpy as np
import bdlib as B
PATHS = 2000
def cells():
    opus, k = {}, 0
    for cand in (0.5, 1.0):
        for inc in (0.0, 0.7):
            for K in (1, 5):
                for rho in (0.0, 0.5, 0.9):
                    k += 1
                    opus[(cand, inc, K, rho)] = 2000 + k
    out, j, j2 = [], 100, 200
    for cand, inc in ((1.0, 0.7), (1.2, 0.7), (2.0, 0.7), (0.5, 0.0), (1.0, 0.0), (0.5, 0.7)):
        for K in (1, 5):
            for rho in (0.5, 0.9):
                if (cand, inc, K, rho) in opus: seed = opus[(cand, inc, K, rho)]
                elif cand == 1.2: j2 += 1; seed = 2000 + j2
                else: j += 1; seed = 2000 + j
                out.append((seed, cand, inc, K, rho))
    return out
def go(c, T=2520, dist="normal", paths=PATHS, tag="power", phi=0.1):
    seed, cand, inc, K, rho = c
    srs = [inc] * K + [cand]
    fr = B.run_cell(seed, K + 1, T, srs, rho, max(20, 600 // (K + 1)), paths, dist, phi=phi)
    recs = []
    for lab, f in fr.items():
        d, par = lab.split("|", 1)
        fe = f[:, -1]
        fn = f[:, :-1].min(axis=1) if K > 1 else np.full(len(fe), np.inf)
        first = np.minimum(fe, fn)
        cell = dict(cand_sharpe=cand, inc_sharpe=inc, K=K, rho=rho, seed=seed, paths=paths, T=T, dist=dist)
        for h in (250, 500, 1000):
            for name, v in (("P_edge_by", np.mean(fe <= h)), ("P_noedge_any_by", np.mean(fn <= h)),
                            ("P_first_change_is_edge_by", np.mean((first <= h) & (fe <= fn))),
                            ("P_first_change_is_noedge_by", np.mean((first <= h) & (fn < fe)))):
                recs.append(dict(stage=tag, measure="power", design=d, params=par, cell=cell, horizon=h, metric=name, value=round(float(v), 4)))
        for q in (0.5, 0.8):
            recs.append(dict(stage=tag, measure="power", design=d, params=par, cell=cell, horizon=T, metric=f"sessions_to_{int(q*100)}pct", value=B.qday(fe, q)))
    return recs
if __name__ == "__main__":
    recs = []
    t0 = time.time()
    for c in sorted(cells(), key=lambda c: c[3]):
        recs += go(c)
        print(c, round(time.time() - t0), flush=True)
        json.dump(recs, open("stage_power.json", "w"))
