"""Robustness: the worst and best cells of table 1 (null) and table 2 (power, positive advantage only),
re-run with Student t (4 df, scaled to the same vol), GARCH(1,1) (a=0.08, b=0.90, unit unconditional
variance, driven by the incumbent's shock and applied to every series), and AR(1) returns (phi=0.1).
Cells are read from sim_null.json and sim_power.json. Seeds 4000+ (listed in the output).

PYTHONPATH=<repo root> python robust.py -> sim_robust.json (reads sim.py's output from the same folder)
"""
import json
import sys

import numpy as np

from pathlib import Path as _P
import os as _os, tempfile as _tf
HERE = _P(__file__).resolve().parent
ROOT = HERE.parents[4]
OUTDIR = _os.environ.get("SIM_OUT") or _tf.gettempdir()      # outputs go here, never into the checkout
sys.path.insert(0, str(HERE))
import sim  # noqa: E402

D = _os.path.join(OUTDIR, "")


def main():
    null = json.load(open(D + "sim_null.json"))["table1_null"]
    power = json.load(open(D + "sim_power.json"))["table2_power"]
    worst_n = max(null, key=lambda r: r["P_change_by_500"])
    best_n = min(null, key=lambda r: (r["P_change_by_500"], -r["true_sharpe_all"], r["rho"]))
    pos = [r for r in power if r["advantage"] > 0]
    worst_p = min(pos, key=lambda r: (r["P_edge_by_500"], r["P_edge_by_250"]))
    best_p = max(pos, key=lambda r: (r["P_edge_by_500"], r["P_edge_by_250"]))
    out = {"picked": {"null_worst": worst_n, "null_best": best_n, "power_worst": worst_p, "power_best": best_p},
           "null": [], "power": []}
    seed = 4000
    for dist in ("normal", "t", "garch", "ar"):
        for tag, r in (("worst", worst_n), ("best", best_n)):
            seed += 1
            K, S, rho, N = r["K"], r["true_sharpe_all"], r["rho"], r["N"]
            fr = sim.run(seed, K + 1, 500, [S] * (K + 1), rho, dist, [N], batch=max(20, 2000 // (K + 1)))
            f = fr[N].min(axis=1)
            row = {"cell": tag, "dist": dist, "S": S, "K": K, "rho": rho, "N": N, "seed": seed, "paths": sim.PATHS}
            for h in sim.HORIZONS:
                row[f"P_change_by_{h}"] = round(float(np.mean(f <= h)), 4)
            out["null"].append(row)
            print(row, flush=True)
        for tag, r in (("worst", worst_p), ("best", best_p)):
            seed += 1
            K, rho, N = r["K"], r["rho"], r["N"]
            srs = [r["inc_sharpe"]] * K + [r["cand_sharpe"]]
            fr = sim.run(seed, K + 1, 2520, srs, rho, dist, [N], batch=max(20, 600 // (K + 1)))
            fe = fr[N][:, -1]
            row = {"cell": tag, "dist": dist, "cand": r["cand_sharpe"], "inc": r["inc_sharpe"], "K": K, "rho": rho,
                   "N": N, "seed": seed, "paths": sim.PATHS, "edge_sessions_50pct": sim.quant_day(fe, 0.5),
                   "edge_sessions_80pct": sim.quant_day(fe, 0.8)}
            for h in (60, 250, 500):
                row[f"P_edge_by_{h}"] = round(float(np.mean(fe <= h)), 4)
            out["power"].append(row)
            print(row, flush=True)
    json.dump(out, open(D + "sim_robust.json", "w"), indent=1)


if __name__ == "__main__":
    main()
