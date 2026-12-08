"""Build results.json and the markdown tables (tables.txt) from sim2_*.json, check.json, validate.json.
PYTHONPATH=. python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/summarize.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OPUS = json.load(open(os.path.join(HERE, "..", "sim-opus", "results.json")))
L = lambda f: json.load(open(os.path.join(HERE, f)))
null, power, sweep = L("sim2_null.json"), L("sim2_power.json"), L("sim2_sweep.json")
robust = L("sim2_robust.json") if os.path.exists(os.path.join(HERE, "sim2_robust.json")) else None
out = []
p = lambda x: f"{100 * x:.1f}"

# column pairs per variant: (as-coded analogue, N=168 analogue)
def cols(v, K, rho):
    if v == "V0" or v in ("V3a", "V3c"):
        return f"{v}|N={K + 1}", f"{v}|N=168"
    if v == "V3b":
        import variants as V
        ne = V.avg_link_clusters(V.true_corr(K + 1, rho))
        return f"V3b|Neff_fwd={ne}", "V3b|Neff=11"
    return f"{v}|m=K", f"{v}|m=168"


sys.path.insert(0, HERE)
NR = {}
for r in null["rows"]:
    NR[(r["variant"], r["true_sharpe_all"], r["K"], r["rho"])] = r
OP = {(r["true_sharpe_all"], r["K"], r["rho"], r["N"]): r for r in OPUS["table1_null"]}

out.append("TABLE 1a: V0 reproduction (this run / SIM Opus), N as coded, same seeds")
out.append("| Shared Sharpe | K | Corr. | by 60 | by 120 | by 250 | by 500 |")
out.append("|---|---|---|---|---|---|---|")
repro = []
for S, K, rho in ((0.0, 1, 0.5), (0.0, 5, 0.99), (0.0, 20, 0.9), (0.7, 1, 0.9), (0.7, 5, 0.99), (0.7, 20, 0.5)):
    a = NR[(f"V0|N={K + 1}", S, K, rho)]; b = OP[(S, K, rho, K + 1)]
    out.append(f"| {S} | {K} | {rho} | " + " | ".join(f"{p(a[f'P_change_by_{h}'])} / {p(b[f'P_change_by_{h}'])}" for h in (60, 120, 250, 500)) + " |")
maxdiff = max(abs(NR[(f"V0|N={N}", S, K, rho)][f"P_change_by_{h}"] - OP[(S, K, rho, N)][f"P_change_by_{h}"])
              for (S, K, rho, N) in OP for h in (60, 120, 250, 500))
out.append(f"max abs gap over all 48 Opus null rows x 4 horizons: {maxdiff}")

for v, title in (("V1", "V1 paired test (Memmel) replaces limb 4, m=K | m=168"),
                 ("V1s", "V1s scaled-difference t-test, m=K | m=168"),
                 ("V3a", "V3a option (a), N=K+1 | N=168"), ("V3b", "V3b option (b), Neff from forward file | Neff=11"),
                 ("V3c", "V3c option (c), N=K+1 | N=168"), ("V4", "V4 OBF illustration, m=K | m=168")):
    out.append(f"\nTABLE 1 {title}")
    out.append("| Shared Sharpe | K | Corr. | as coded: by 60 | by 120 | by 250 | by 500 | 168: by 60 | by 120 | by 250 | by 500 |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for S in (0.0, 0.7):
        for K in (1, 5, 20):
            for rho in (0.0, 0.5, 0.9, 0.99, 0.999):
                if (f"V0|N={K + 1}", S, K, rho) not in NR:
                    continue
                c1, c2 = cols(v, K, rho)
                a, b = NR[(c1, S, K, rho)], NR[(c2, S, K, rho)]
                out.append(f"| {S} | {K} | {rho} | " + " | ".join(p(a[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)) + " | "
                           + " | ".join(p(b[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)) + " |")

# compact: by 500 every variant
out.append("\nTABLE 1 compact, by 250 / by 500, first column of each variant (as-coded analogue)")
VS = ("V0", "V1", "V1s", "V1no5", "V3a", "V3b", "V3c", "V4")
out.append("| S | K | rho | " + " | ".join(VS) + " |")
out.append("|---|---|---|" + "---|" * len(VS))
for S in (0.0, 0.7):
    for K in (1, 5, 20):
        for rho in (0.0, 0.5, 0.9, 0.99, 0.999):
            if (f"V0|N={K + 1}", S, K, rho) not in NR:
                continue
            out.append(f"| {S} | {K} | {rho} | " + " | ".join(
                f"{p(NR[(cols(v, K, rho)[0], S, K, rho)]['P_change_by_250'])} / {p(NR[(cols(v, K, rho)[0], S, K, rho)]['P_change_by_500'])}" for v in VS) + " |")
out.append("\nsame, second column (N=168 / m=168 / Neff=11)")
for S in (0.0, 0.7):
    for K in (1, 5, 20):
        for rho in (0.0, 0.5, 0.9, 0.99, 0.999):
            if (f"V0|N={K + 1}", S, K, rho) not in NR:
                continue
            out.append(f"| {S} | {K} | {rho} | " + " | ".join(
                f"{p(NR[(cols(v, K, rho)[1], S, K, rho)]['P_change_by_250'])} / {p(NR[(cols(v, K, rho)[1], S, K, rho)]['P_change_by_500'])}" for v in VS) + " |")

# table 2
PR = {(r["variant"], r["cand_sharpe"], r["inc_sharpe"], r["K"], r["rho"]): r for r in power["rows"]}
out.append("\nTABLE 2 power: by 60 / 250 / 500 ; sessions to 50% ; to 80% (horizon 2520)")
for v in VS:
    out.append(f"\n{v}")
    out.append("| Cand vs inc | K | Corr. | col 1: by 60/250/500 | 50% | 80% | col 2: by 60/250/500 | 50% | 80% | col1 no-edge any by 250 |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    for cand, inc in ((0.5, 0.0), (1.0, 0.0), (1.0, 0.7), (2.0, 0.7), (0.5, 0.7)):
        for K in (1, 5):
            for rho in (0.5, 0.9):
                c1, c2 = cols(v, K, rho)
                a, b = PR[(c1, cand, inc, K, rho)], PR[(c2, cand, inc, K, rho)]
                f = lambda x: "over" if x is None else f"{x:,}"
                out.append(f"| {cand} vs {inc} | {K} | {rho} | {p(a['P_edge_by_60'])} / {p(a['P_edge_by_250'])} / {p(a['P_edge_by_500'])} | "
                           f"{f(a['edge_sessions_50pct'])} | {f(a['edge_sessions_80pct'])} | "
                           f"{p(b['P_edge_by_60'])} / {p(b['P_edge_by_250'])} / {p(b['P_edge_by_500'])} | {f(b['edge_sessions_50pct'])} | {f(b['edge_sessions_80pct'])} | "
                           f"{p(a['P_noedge_any_by_250']) if K > 1 else '-'} |")

# table 3 ordering
out.append("\nTABLE 3 ordering by 250: better(1.0 vs 0.7)/clone(0.7 vs 0.7) ; worse(0.5 vs 0.7)/clone. K=1 across cells; K=5 within cell per candidate")
out.append("| Variant | col | K=1 rho 0.5: better/clone | worse/clone | K=1 rho 0.9: better/clone | worse/clone | K=5 rho 0.5 within: better/clone | worse/clone | K=5 rho 0.9 within | worse/clone |")
out.append("|---|---|---|---|---|---|---|---|---|---|")
ratios = {}


def rat(a, b):
    return None if b == 0 else round(a / b, 2)


for v in VS:
    for ci in (0, 1):
        cells = []
        for rho in (0.5, 0.9):
            c = cols(v, 1, rho)[ci]
            clone = NR[(c, 0.7, 1, rho)]["P_change_by_250"]
            bet = PR[(c, 1.0, 0.7, 1, rho)]["P_edge_by_250"]
            wor = PR[(c, 0.5, 0.7, 1, rho)]["P_edge_by_250"]
            cells += [(bet, clone), (wor, clone)]
        for rho in (0.5, 0.9):
            c = cols(v, 5, rho)[ci]
            rb = PR[(c, 1.0, 0.7, 5, rho)]; rw = PR[(c, 0.5, 0.7, 5, rho)]
            cells += [(rb["P_first_change_is_edge_by_250"], rb["P_first_change_is_noedge_by_250"] / 4),
                      (rw["P_first_change_is_edge_by_250"], rw["P_first_change_is_noedge_by_250"] / 4)]
        rs = [rat(a, b) for a, b in cells]
        ratios[f"{v}|col{ci + 1}"] = {"cells": cells, "ratios": rs}
        out.append(f"| {v} | {cols(v, 1, 0.5)[ci].split('|')[1]} | " + " | ".join(
            f"{r} ({p(a)}/{p(b)})" if r is not None else f"n/a ({p(a)}/{p(b)})" for r, (a, b) in zip(rs, cells)) + " |")

# table 4: smallest lead with P(pass by 252) >= 0.8
SW = {}
for r in sweep["rows"]:
    SW.setdefault((r["variant"], r["inc_sharpe"], r["rho"]), []).append((r["advantage"], r["P_pass_by_252"]))
out.append("\nTABLE 4 smallest lead at 80% within 252 sessions (K=1); 'none: x%' = best on grid up to 6.0")
out.append("| Variant | col | inc 0 rho 0 | inc 0 rho 0.5 | inc 0 rho 0.9 | inc 0.7 rho 0 | inc 0.7 rho 0.5 | inc 0.7 rho 0.9 |")
out.append("|---|---|---|---|---|---|---|---|")
t4 = {}
for v in VS:
    for ci in (0, 1):
        cs = []
        for inc in (0.0, 0.7):
            for rho in (0.0, 0.5, 0.9):
                c = cols(v, 1, rho)[ci]
                pts = sorted(SW[(c, inc, rho)])
                val = None
                for (a0, p0), (a1, p1) in zip(pts, pts[1:]):
                    if p0 >= 0.8:
                        val = a0; break
                    if p1 >= 0.8:
                        val = round(a0 + (0.8 - p0) * (a1 - a0) / (p1 - p0), 2); break
                s = str(val) if val is not None else f"none: {p(max(q for _, q in pts))}%"
                cs.append(s)
                t4[f"{c}|inc={inc}|rho={rho}"] = {"lead_80": val, "grid": pts}
        out.append(f"| {v} | {cols(v, 1, 0.5)[ci].split('|')[1]} | " + " | ".join(cs) + " |")

# spec-21 edges: 2, 5, 10% a year = Sharpe lead 0.13, 0.33, 0.67 at 15% vol
if robust:
    w = robust["worst_null_cell"]
    out.append(f"\nTABLE 5 robustness; worst no-edge cell of {robust['variant']}: S={w['true_sharpe_all']} K={w['K']} rho={w['rho']}")
    out.append("| Returns | Variant | no-edge by 60/120/250/500 | power 1.0 vs 0.7 K=1 rho 0.9: by 250 | sessions to 50% |")
    out.append("|---|---|---|---|---|")
    for d in ("normal", "t", "garch", "ar"):
        for r in [x for x in robust["null"] if x["dist"] == d]:
            v = r["variant"]
            pw = next((x for x in robust["power"] if x["dist"] == d and x["variant"] == (v if not v.startswith("V0") else "V0|N=2")), None)
            out.append(f"| {d} | {v} | " + " / ".join(p(r[f"P_change_by_{h}"]) for h in (60, 120, 250, 500))
                       + f" | {p(pw['P_edge_by_250'])} | {pw['edge_sessions_50pct'] or 'over'} |")

open(os.path.join(HERE, "tables.txt"), "w").write("\n".join(out) + "\n")
res = {"notes": "SIM2, synthetic returns only. See REPORT.md. Seeds per row; paths 2000 per cell.",
       "harness_validate": L("validate.json"), "checks": L("check.json"),
       "v0_max_abs_gap_vs_sim_opus": maxdiff,
       "table1_null": null["rows"], "table2_power": power["rows"], "table3_ordering": ratios,
       "table4_smallest_lead": t4, "table4_sweep_rows": sweep["rows"], "table5_robust": robust,
       "degenerate_inputs": L("degenerate.json"), "obf_bounds": null["obf_bounds"], "q_unlike": null["q_unlike"],
       "seconds": {"null": null["seconds"], "power": power["seconds"], "sweep": sweep["seconds"]}}
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1)
print("\n".join(out))
