"""Collect every table into results.json and compute the luck-vs-edge ratios for the verdicts.

Ratio = P(the edge candidate is adopted by h) / P(a zero-edge candidate is adopted by h) in the matching null
cell (same K, rho, N, incumbent Sharpe). With equal prior odds of edge and no edge, ratio > 1 means a change
seen by h is more likely edge than luck. python summarize.py (no repo import needed).
"""
import json

import os, tempfile
D = os.path.join(os.environ.get("SIM_OUT") or tempfile.gettempdir(), "")
null = json.load(open(D + "sim_null.json"))["table1_null"]
power = json.load(open(D + "sim_power.json"))["table2_power"]
nullix = {(r["true_sharpe_all"], r["K"], r["rho"], r["N"]): r for r in null}
ver = []
for p in power:
    n = nullix.get((p["inc_sharpe"], p["K"], p["rho"], p["N"]))
    if n is None:
        continue
    row = {k: p[k] for k in ("cand_sharpe", "inc_sharpe", "advantage", "K", "rho", "N")}
    for h, nk in ((63, "P_by_63"), (126, "P_by_126"), (252, "P_by_252")):
        pe, pn = p[f"P_edge_by_{h}"], n[nk]
        row[f"edge_{h}"], row[f"null_{h}"] = pe, pn
        row[f"ratio_{h}"] = None if pn == 0 else round(pe / pn, 2)
    ver.append(row)
    print(row)
out = {
    "notes": "Every series 15%/yr vol, daily, $2,000 curves rounded to cents. Series 0 = rule in force = shadow. "
             "Change = any candidate passes all six limbs of scripts/loop_decision.evidence() on a day (first "
             "change only). Paths per cell 2000. N 'as coded' = K+1 (empty registry, empty results dir: "
             "confirmed by loop_decision.main in edge_results.json).",
    "validation_fast_vs_real_evidence": json.load(open(D + "validate.json")),
    "table1_null": null,
    "table2_power": power,
    "table3_robust": json.load(open(D + "sim_robust.json")),
    "table4_edge_inputs": json.load(open(D + "edge_results.json")),
    "table5_detect_sweep_K1": json.load(open(D + "sim_sweep.json"))["table5_sweep"],
    "table5_detect_sweep_K5": json.load(open(D + "sim_sweep5.json"))["table5_sweep_k5"],
    "verdict_ratios": ver,
}
json.dump(out, open(D + "results.json", "w"), indent=1)
