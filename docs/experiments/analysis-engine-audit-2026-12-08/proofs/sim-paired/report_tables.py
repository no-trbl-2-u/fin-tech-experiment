"""Report-format tables from results.json -> report_tables.txt (pasted into REPORT.md)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json")))
p = lambda x: f"{100 * x:.1f}"
NR = {(r["variant"], r["true_sharpe_all"], r["K"], r["rho"]): r for r in R["table1_null"]}
PR = {(r["variant"], r["cand_sharpe"], r["inc_sharpe"], r["K"], r["rho"]): r for r in R["table2_power"]}
def neff(K, rho): return 1 if rho >= 0.9 else K + 1
def cols(v, K, rho):
    if v in ("V0", "V3a", "V3c"): return f"{v}|N={K+1}", f"{v}|N=168"
    if v == "V3b": return f"V3b|Neff_fwd={neff(K, rho)}", "V3b|Neff=11"
    return f"{v}|m=K", f"{v}|m=168"
o = []
cells = [(S, K, r) for S in (0.0, 0.7) for K in (1, 5, 20) for r in (0.0, 0.5, 0.9, 0.99, 0.999) if (f"V0|N={K+1}", S, K, r) in NR]
o.append("T1-V1")
for S, K, r in cells:
    a, b = NR[(f"V1|m=K", S, K, r)], NR[(f"V1|m=168", S, K, r)]
    o.append(f"| {S} | {K} | {r} | " + " | ".join(p(a[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)) + " | " + " | ".join(p(b[f"P_change_by_{h}"]) for h in (60, 120, 250, 500)) + " |")
o.append("T1-compact")
for S, K, r in cells:
    row = []
    for v in ("V0", "V1", "V3a", "V3b", "V3c", "V4"):
        c1, c2 = cols(v, K, r)
        row.append(f"{p(NR[(c1, S, K, r)]['P_change_by_500'])} / {p(NR[(c2, S, K, r)]['P_change_by_500'])}")
    o.append(f"| {S} | {K} | {r} | " + " | ".join(row) + " |")
f = lambda x: "over" if x is None else f"{x:,}"
for v in ("V0", "V1"):
    o.append(f"T2-{v}")
    for cand, inc in ((0.5, 0.0), (1.0, 0.0), (1.0, 0.7), (2.0, 0.7), (0.5, 0.7)):
        for K in (1, 5):
            for r in (0.5, 0.9):
                c1, c2 = cols(v, K, r)
                a, b = PR[(c1, cand, inc, K, r)], PR[(c2, cand, inc, K, r)]
                o.append(f"| {cand} vs {inc} | {K} | {r} | {p(a['P_edge_by_60'])} / {p(a['P_edge_by_250'])} / {p(a['P_edge_by_500'])} | {f(a['edge_sessions_50pct'])} / {f(a['edge_sessions_80pct'])} | {p(b['P_edge_by_60'])} / {p(b['P_edge_by_250'])} / {p(b['P_edge_by_500'])} | {f(b['edge_sessions_50pct'])} / {f(b['edge_sessions_80pct'])} |")
o.append("T2-others (by 250, col1 / col2; sessions to 50% col1)")
for cand, inc in ((0.5, 0.0), (1.0, 0.0), (1.0, 0.7), (2.0, 0.7), (0.5, 0.7)):
    for K in (1, 5):
        for r in (0.5, 0.9):
            row = []
            for v in ("V3a", "V3b", "V3c", "V4"):
                c1, c2 = cols(v, K, r)
                a, b = PR[(c1, cand, inc, K, r)], PR[(c2, cand, inc, K, r)]
                row.append(f"{p(a['P_edge_by_250'])} / {p(b['P_edge_by_250'])}; {f(a['edge_sessions_50pct'])}")
            o.append(f"| {cand} vs {inc} | {K} | {r} | " + " | ".join(row) + " |")
open(os.path.join(HERE, "report_tables.txt"), "w").write("\n".join(o) + "\n")
print("\n".join(o))
