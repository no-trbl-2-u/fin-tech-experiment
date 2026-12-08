"""Table 3: robustness. Worst and best cell of Table 1 (by P(change within 500), policy 'any') and of Table 2 (by
P(pass within 500), then by t80) re-run with Student-t (df 3 and 4, shared mixing, unit variance), GARCH(1,1)
(alpha .10, beta .85, own per-series, Gaussian innovations) and AR(1) phi=0.1. Same seeds as the base cell
(common random numbers) so the Gaussian row reproduces the base cell."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import json
import numpy as np
from sim_core import *
t1 = json.load(open("table1.json")); t2 = json.load(open("table2.json"))
P = int(_os.environ.get("SIM_PATHS", 4000))
KINDS = [("gauss", {}), ("t_df3", dict(kind="t", df=3.0)), ("t_df4", dict(kind="t", df=4.0)),
         ("garch11", dict(kind="garch")), ("ar1_0.1", dict(kind="ar1", phi=0.1))]
out = {"table1": [], "table2": []}
rows = [r for r in t1 if r["policy"] == "any"]
pick1 = {"worst": max(rows, key=lambda r: r["p_change_by"]["500"]), "best": min(rows, key=lambda r: (r["p_change_by"]["500"], r["K"]))}
# best = lowest rate; among ties prefer the smallest K (most informative zero)
rows2 = t2
pick2 = {"best": min(rows2, key=lambda r: (r["t80"] is None, r["t80"] or 0)),
         "worst": min(rows2, key=lambda r: (r["p_by"]["500"], -(r["t80"] or 1e9)))}
for tag, r in pick1.items():
    K, rho, sr, nt = r["K"], r["rho"], r["common_true_sharpe"], r["n_trials"]
    for name, kw in KINDS:
        kw = dict(kw); kind = kw.pop("kind", "gauss")
        res = run_cell(r["cell_id"], P, 499, [sr] * (K + 1), rho, [nt], kind=kind, **kw)[nt]["any"]
        out["table1"].append({"cell": tag, "K": K, "rho": rho, "common_true_sharpe": sr, "n_trials": nt, "dist": name,
                              "paths": P, "cell_id": r["cell_id"], "p_change_by": {str(h): float(np.mean(res <= h)) for h in (60, 120, 250, 500)}})
        print(tag, name, out["table1"][-1]["p_change_by"], flush=True)
for tag, r in pick2.items():
    sc, si, rho, nt = r["sharpe_candidate"], r["sharpe_incumbent"], r["rho"], r["n_trials"]
    for name, kw in KINDS:
        kw = dict(kw); kind = kw.pop("kind", "gauss")
        res = run_cell(r["cell_id"], P, 1999, [si, sc], rho, [nt], kind=kind, **kw)[nt]["any"]
        out["table2"].append({"cell": tag, "sharpe_candidate": sc, "sharpe_incumbent": si, "rho": rho, "n_trials": nt, "dist": name,
                              "paths": P, "cell_id": r["cell_id"], "t50": quantile_day(res, .5), "t80": quantile_day(res, .8),
                              "p_by": {str(h): float(np.mean(res <= h)) for h in (60, 250, 500, 1000, 2000)}})
        print(tag, name, out["table2"][-1], flush=True)
json.dump(out, open("table3.json", "w"), indent=1)
