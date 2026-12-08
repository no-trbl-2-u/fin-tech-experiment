"""Measure 4: smallest lead with P(pass within h) >= 0.8, K = 1, h = 252, 504, 1260. 2000 paths, T = 1260.
Seeds 3000+k (grid 0.5..6, as SIM2's sweep) and 6000+k (0.25, 0.75, 1.25)."""
import json, time
import numpy as np
import bdlib as B
PATHS = 2000
def cells():
    out, k = [], 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0):
                k += 1; out.append((3000 + k, inc, rho, adv))
    k = 0
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in (0.25, 0.75, 1.25):
                k += 1; out.append((6000 + k, inc, rho, adv))
    return out
if __name__ == "__main__":
    recs, t0 = [], time.time()
    for seed, inc, rho, adv in cells():
        fr = B.run_cell(seed, 2, 1260, [inc, inc + adv], rho, 1000, PATHS)
        for lab, f in fr.items():
            d, par = lab.split("|", 1)
            for h in (252, 504, 1260):
                recs.append(dict(stage="sweep", measure="lead_sweep", design=d, params=par, cell=dict(inc_sharpe=inc, rho=rho, lead=adv, seed=seed, paths=PATHS, K=1, T=1260), horizon=h, metric="P_pass_within", value=round(float(np.mean(f[:, 0] <= h)), 4)))
        print(seed, inc, rho, adv, round(time.time() - t0), flush=True)
        json.dump(recs, open("stage_sweep.json", "w"))
