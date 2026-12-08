"""Table 2: power. One candidate (K=1), annual vol 15% both, true Sharpe cand vs incumbent. Horizon 2000 curve points."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import json
import numpy as np
from sim_core import *
P = int(_os.environ.get("SIM_PATHS", 4000)); T = 1999
res = []
cid = 0
for (sc, si) in [(0.5, 0.0), (1.0, 0.0), (0.5, 0.7), (1.0, 0.7)]:
    for rho in (0.0, 0.5, 0.9):
        cid += 1
        r = run_cell(500 + cid, P, T, [si, sc], rho, [2, 168])
        for nt in (2, 168):
            fp = r[nt]["any"]
            res.append({"sharpe_candidate": sc, "sharpe_incumbent": si, "rho": rho, "n_trials": nt,
                        "n_trials_kind": "coded" if nt == 2 else "registry168", "paths": P, "cell_id": 500 + cid,
                        "t50": quantile_day(fp, 0.5), "t80": quantile_day(fp, 0.8),
                        "p_by": {str(h): float(np.mean(fp <= h)) for h in (60, 120, 250, 500, 1000, 2000)}})
        print(sc, si, rho, flush=True)
json.dump(res, open("table2.json", "w"), indent=1)

# minimum detectable advantage within one year (252 sessions) at 80% power; rho=0.5, K=1
mde = []
cid = 0
for si in (0.0, 0.7):
    for delta in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0):
        cid += 1
        r = run_cell(700 + cid, P, 251, [si, si + delta], 0.5, [2, 168])
        for nt in (2, 168):
            fp = r[nt]["any"]
            mde.append({"sharpe_incumbent": si, "advantage": delta, "n_trials": nt,
                        "p_pass_within_252": float(np.mean(fp <= 252)), "p_pass_within_126": float(np.mean(fp <= 126)),
                        "p_pass_within_63": float(np.mean(fp <= 63))})
json.dump(mde, open("table2_mde.json", "w"), indent=1)
print("done")
