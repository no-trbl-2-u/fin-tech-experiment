import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import json, numpy as np
t1 = json.load(open("table1.json")); t2 = json.load(open("table2.json")); mde = json.load(open("table2_mde.json"))
t2b = json.load(open("table2b.json")); t3 = json.load(open("table3.json")); t4 = json.load(open("table4.json"))
val = json.load(open("validate_real.json"))
def interp(rows, sinc, nt, target=0.8):
    pts = sorted((r["advantage"], r["p_pass_within_252"]) for r in rows if r["sharpe_incumbent"] == sinc and r["n_trials"] == nt)
    for (a, pa), (b, pb) in zip(pts, pts[1:]):
        if pa < target <= pb: return round(a + (target - pa) / (pb - pa) * (b - a), 2)
    return None if pts[-1][1] < target else pts[0][0]
mdeS = {f"incumbent_{si}_N{nt}": {"min_true_sharpe_advantage_for_80pct_within_252": interp(mde, si, nt),
        "max_p_in_grid": max(r["p_pass_within_252"] for r in mde if r["sharpe_incumbent"] == si and r["n_trials"] == nt)}
        for si in (0.0, 0.7) for nt in (2, 168)}
# luck share for changes within 60/120/250 sessions, K=1 rho=.5
def p1(sr, nt): r = [x for x in t1 if x["K"] == 1 and x["rho"] == 0.5 and x["common_true_sharpe"] == sr and x["n_trials"] == nt and x["policy"] == "any"][0]; return r["p_change_by"]
def p2(sc, si, nt): r = [x for x in t2 if x["sharpe_candidate"] == sc and x["sharpe_incumbent"] == si and x["rho"] == 0.5 and x["n_trials"] == nt][0]; return r["p_by"]
verd = []
for nt in (2, 168):
    for (null_sr, sc, si) in [(0.0, 0.5, 0.0), (0.0, 1.0, 0.0), (0.7, 1.0, 0.7), (0.7, 0.5, 0.7)]:
        n, e = p1(null_sr, nt), p2(sc, si, nt)
        for h, lab in (("60", "~3m"), ("120", "~6m"), ("250", "~12m")):
            for prior in (0.5, 0.1):
                luck = n[h] * (1 - prior) / (n[h] * (1 - prior) + e[h] * prior) if (n[h] + e[h]) > 0 else None
                verd.append({"n_trials": nt, "null_true_sharpe": null_sr, "edge_scenario": f"cand {sc} vs inc {si}", "horizon": lab, "sessions": int(h),
                             "p_change_if_no_edge": n[h], "p_change_if_edge": e[h], "prior_edge": prior, "share_of_changes_that_are_luck": luck})
json.dump({"seed": 20261208, "paths_per_cell": 4000, "validation_vs_real_functions": val, "table1_false_change": t1,
           "table2_power": t2, "table2_mde_252": mde, "table2_mde_summary": mdeS, "table2b_eight_rule_forward_file": t2b,
           "table3_robustness": t3, "table4_edge_inputs": t4, "verdict_luck_vs_edge": verd}, open("results.json", "w"), indent=1, default=str)
print(json.dumps(mdeS, indent=1))
for v in verd:
    if v["prior_edge"] == 0.5 and v["null_true_sharpe"] in (0.0, 0.7): print(v["n_trials"], v["null_true_sharpe"], v["edge_scenario"], v["horizon"], round(v["p_change_if_no_edge"], 3), round(v["p_change_if_edge"], 3), None if v["share_of_changes_that_are_luck"] is None else round(v["share_of_changes_that_are_luck"], 2))
