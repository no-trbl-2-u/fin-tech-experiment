"""B0 and B1 against the stored SIM (sim-opus/results.json) and SIM2 (sim-paired/results.json) tables.
Same seeds and batch splits, so the first 500 (null), 2,520 (power) and 252 (sweep) sessions are the same
paths. Reads res_null.json, res_power.json, res_sweep.json. python repro.py -> repro.json"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("REPO", "/home/user/fin-tech-experiment")
PR = os.path.join(REPO, "docs/experiments/analysis-engine-audit-2026-12-08/proofs")
sim = json.load(open(os.path.join(PR, "sim-opus/results.json")))
sim2 = json.load(open(os.path.join(PR, "sim-paired/results.json")))
J = lambda f: json.load(open(os.path.join(HERE, f))) if os.path.exists(os.path.join(HERE, f)) else None
out = {}


def gap(pairs):
    g = [abs(a - b) for a, b in pairs if a is not None and b is not None]
    nm = sum(1 for a, b in pairs if (a is None) != (b is None))
    return {"compared": len(pairs), "max_abs_gap": max(g) if g else None, "none_mismatch": nm}


null = J("res_null.json")
if null:
    mine = {(r["design"], r["S"], r["K"], r["rho"]): r for r in null["rows"]}
    pr = []
    for r in sim["table1_null"]:
        lab = "B0|N=K+1" if r["N"] == r["K"] + 1 else "B0|N=168"
        m = mine[(lab, r["true_sharpe_all"], r["K"], r["rho"])]
        pr += [(m[f"P_by_{h}"], r[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)]
    out["B0_vs_SIM_table1"] = gap(pr)
    pr = []
    for r in sim2["table1_null"]:
        v = r["variant"]
        if v in ("V1|m=K", "V1|m=168"):
            m = mine[(v.replace("V1", "B1"), r["true_sharpe_all"], r["K"], r["rho"])]
            pr += [(m[f"P_by_{h}"], r[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)]
    out["B1_vs_SIM2_table1b"] = gap(pr)
power = J("res_power.json")
if power:
    mine = {(r["design"], r["cand"], r["inc"], r["K"], r["rho"]): r for r in power["rows"] if r["dist"] == "normal"}
    for tag, vs in (("B0", ("V0|N=2", "V0|N=6", "V0|N=168")), ("B1", ("V1|m=K", "V1|m=168"))):
        pr = []
        for r in sim2["table2_power"]:
            if r["variant"] not in vs:
                continue
            lab = ("B0|N=168" if r["variant"].endswith("168") else "B0|N=K+1") if tag == "B0" else r["variant"].replace("V1", "B1")
            m = mine[(lab, r["cand_sharpe"], r["inc_sharpe"], r["K"], r["rho"])]
            pr += [(m[f"P_edge_by_{h}"], r[f"P_edge_by_{h}"]) for h in (250, 500)]
            pr += [(m["s50"], r["edge_sessions_50pct"]), (m["s80"], r["edge_sessions_80pct"])]
        out[f"{tag}_vs_SIM2_table2"] = gap(pr)
sweep = J("res_sweep.json")
if sweep:
    mine = {(r["design"], r["inc"], r["rho"], r["lead"]): r for r in sweep["rows"]}
    for tag, vs in (("B0", ("V0|N=2", "V0|N=168")), ("B1", ("V1|m=K", "V1|m=168"))):
        pr = []
        for r in sim2["table4_sweep_rows"]:
            if r["variant"] not in vs:
                continue
            lab = ("B0|N=168" if r["variant"].endswith("168") else "B0|N=K+1") if tag == "B0" else r["variant"].replace("V1", "B1")
            k = (lab, r["inc_sharpe"], r["rho"], r["advantage"])
            if k in mine:
                pr += [(mine[k]["P_by_252"], r["P_pass_by_252"]), (mine[k]["P_by_126"], r["P_pass_by_126"])]
        out[f"{tag}_vs_SIM2_sweep"] = gap(pr)
json.dump(out, open(os.path.join(HERE, "repro.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
