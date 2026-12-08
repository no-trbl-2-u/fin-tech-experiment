"""Robustness of one variant: its worst no-edge cell (from sim2_null.json, highest P by 500 among the
SIM grid's cells) and the power cell 1.0 vs 0.7, K=1, rho 0.9, re-run with normal, Student t (4 df),
GARCH(1,1) (0.08, 0.90) and AR(1) 0.1 returns, using the harness's gen_equity. Every variant is
computed on the same paths; the chosen one and V0 are reported. Seeds 7001.. (listed in the output).

PYTHONPATH=. python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/robust2.py "V1|m=K"  -> sim2_robust.json beside this file
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim2  # noqa: E402

VARS = sys.argv[1:] or ["V1|m=K", "V1|m=168", "V4|m=K"]
VAR = VARS[0]


def lab_kind(v):
    return v.split("|")[1]


def main():
    null = [r for r in json.load(open(os.path.join(HERE, "sim2_null.json")))["rows"]
            if r["variant"] == VAR and r["rho"] < 0.995]
    worst = max(null, key=lambda r: r["P_change_by_500"])
    base = "V0|N=" if VAR.endswith("m=K") or "N=" not in VAR else "V0|N="
    out = {"variant": VAR, "variants": VARS, "worst_null_cell": worst, "null": [], "power": []}
    seed = 7000
    for dist in ("normal", "t", "garch", "ar"):
        seed += 1
        K, S, rho = worst["K"], worst["true_sharpe_all"], worst["rho"]
        fr = sim2.run_cell(seed, K + 1, 500, [S] * (K + 1), rho, max(20, 2000 // (K + 1)), dist)
        for lab in VARS + [f"V0|N={K + 1}"]:
            a = fr[lab].min(axis=1)
            out["null"].append({"variant": lab, "dist": dist, "S": S, "K": K, "rho": rho, "seed": seed,
                                "paths": sim2.PATHS,
                                **{f"P_change_by_{h}": round(float(np.mean(a <= h)), 4) for h in (60, 120, 250, 500)}})
        seed += 1
        rows = sim2.power_job((seed, 1.0, 0.7, 1, 0.9), dist=dist)
        out["power"] += [r for r in rows if r["variant"] in VARS + ["V0|N=2"]]
        print(dist, [(r["variant"], r["P_change_by_500"]) for r in out["null"][-len(VARS) - 1:]], flush=True)
    json.dump(out, open(os.path.join(HERE, "sim2_robust.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
