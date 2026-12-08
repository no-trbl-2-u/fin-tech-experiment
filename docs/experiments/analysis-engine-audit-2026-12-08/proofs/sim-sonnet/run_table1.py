"""Table 1: false-change rate. No candidate has any true edge: all K+1 series (incumbent + K candidates) share the
same true Sharpe (0.0, or 0.7) and 15% vol; equicorrelated rho. Daily check from session 60.
'coded N' = the registry n the code would give: one forward line per rule in the forward file (K candidates +
the rule in force) = K+1, empty prior registry and empty results dir. 168 = the registry's current size."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import json, sys
import numpy as np
from sim_core import *
P = int(_os.environ.get("SIM_PATHS", 4000)); T = 499          # 499 returns = 500 curve points
HOR = [20, 60, 120, 250, 500]
res = []
cid = 0
for sr in (0.0, 0.7):
    for K in (1, 5, 20):
        for rho in (0.0, 0.5, 0.9, 0.99):
            cid += 1
            nts = [K + 1, 168]
            r = run_cell(100 + cid, P, T, [sr] * (K + 1), rho, nts, leader=True)
            for nt in nts:
                for pol in ("any", "leader"):
                    fp = r[nt][pol]
                    row = {"common_true_sharpe": sr, "K": K, "rho": rho, "n_trials": nt,
                           "n_trials_kind": "coded" if nt == K + 1 else "registry168", "policy": pol, "paths": P,
                           "cell_id": 100 + cid, "p_change_by": {str(h): float(np.mean(fp <= h)) for h in HOR}}
                    res.append(row)
            print(sr, K, rho, {nt: r[nt]["any"][r[nt]["any"] <= 500].size / P for nt in nts}, flush=True)
json.dump(res, open("table1.json", "w"), indent=1)
