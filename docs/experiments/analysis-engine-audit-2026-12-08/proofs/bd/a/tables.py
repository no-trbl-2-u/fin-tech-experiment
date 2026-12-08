"""Builds the report tables (tables.md) and results.json from res_*.json, floor.json, res_gaming.json,
bounds_size.json, check.json, repro.json. python tables.py"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda f: json.load(open(os.path.join(HERE, f))) if os.path.exists(os.path.join(HERE, f)) else None
pc = lambda v: "-" if v is None else f"{100 * v:.1f}"
md = []
res = {}

HEAD_K = ["B0|N=K+1", "B1|m=K", "B2|H=252|m=K", "B2|H=504|m=K", "B3|H=504|m=K", "B4|L=252|m=K",
          "B5|tau=0.5|m=K", "B5|tau=1.0|m=K", "B7b|B2 H=504|d=0.2|m=K", "B7b|B5 tau=1.0|d=0.2|m=K",
          "B8|B2 H=504|lag=10|m=K", "B8|B5 tau=1.0|lag=10|m=K", "B9|p=0.95", "B9|p=0.99", "B10|m=K"]
HEAD_168 = [h.replace("m=K", "m=168").replace("N=K+1", "N=168") for h in HEAD_K if not h.startswith("B9")]
SHORT = lambda h: h.replace("|", " ").replace("tau=", "t").replace(" H=504", "").replace("lag=", "L")

null = J("res_null.json")
if null:
    rows = null["rows"]
    cells = sorted({(r["S"], r["K"], r["rho"]) for r in rows})
    by = {(r["design"], r["S"], r["K"], r["rho"]): r for r in rows}
    designs = sorted({r["design"] for r in rows})
    summ = {}
    for d in designs:
        rr = [by[(d,) + c] for c in cells if (d,) + c in by]
        w5 = max(rr, key=lambda r: r["P_by_500"])
        w10 = max(rr, key=lambda r: r["P_by_1000"])
        summ[d] = {"worst_by_500": w5["P_by_500"], "worst_cell_500": [w5["S"], w5["K"], w5["rho"]],
                   "worst_by_1000": w10["P_by_1000"], "worst_cell_1000": [w10["S"], w10["K"], w10["rho"]],
                   "worst_by_250": max(r["P_by_250"] for r in rr), "worst_by_60": max(r["P_by_60"] for r in rr),
                   "best_by_1000": min(r["P_by_1000"] for r in rr)}
    res["table1_summary"] = summ
    for title, heads in (("1a (m = K, and B9)", HEAD_K), ("1b (m = 168; B0 at N = 168)", HEAD_168)):
        md.append(f"\n**Table {title}: no-edge change rate by 500 / by 1,000 sessions (percent)**\n")
        md.append("| Sharpe | K | Corr. | " + " | ".join(SHORT(h) for h in heads) + " |")
        md.append("|" + "---|" * (3 + len(heads)))
        for c in cells:
            md.append(f"| {c[0]} | {c[1]} | {c[2]} | " + " | ".join(
                f"{pc(by[(h,) + c]['P_by_500'])} / {pc(by[(h,) + c]['P_by_1000'])}" if (h,) + c in by else "-" for h in heads) + " |")
    md.append("\n**Table 1c: every design, worst cell of the grid (percent)**\n")
    md.append("| Design | worst by 60 | by 250 | by 500 | by 1,000 | worst cell (Sharpe, K, corr.) by 1,000 | best cell by 1,000 |")
    md.append("|---|---|---|---|---|---|---|")
    for d in designs:
        s = summ[d]
        md.append(f"| {d} | {pc(s['worst_by_60'])} | {pc(s['worst_by_250'])} | {pc(s['worst_by_500'])} | {pc(s['worst_by_1000'])} | {s['worst_cell_1000']} | {pc(s['best_by_1000'])} |")

power = J("res_power.json")
if power:
    rows = [r for r in power["rows"] if r["dist"] == "normal"]
    by = {(r["design"], r["cand"], r["inc"], r["K"], r["rho"]): r for r in rows}
    cells = sorted({(r["cand"], r["inc"], r["K"], r["rho"]) for r in rows}, key=lambda c: (c[2], c[1], -c[0] if c[0] < c[1] else c[0], c[3]))
    res["table2_power"] = rows
    f = lambda v: "over" if v is None else f"{v:,}"
    for title, heads in (("2a (m = K, and B9)", HEAD_K), ("2b (m = 168; B0 at N = 168)", HEAD_168)):
        md.append(f"\n**Table {title}: edge challenger passes by 250 / 500 / 1,000 (percent); sessions to 50% / 80%**\n")
        md.append("| Cand. vs in force | K | Corr. | " + " | ".join(SHORT(h) for h in heads) + " |")
        md.append("|" + "---|" * (3 + len(heads)))
        for c in cells:
            md.append(f"| {c[0]} vs {c[1]} | {c[2]} | {c[3]} | " + " | ".join(
                (lambda r: f"{pc(r['P_edge_by_250'])}/{pc(r['P_edge_by_500'])}/{pc(r['P_edge_by_1000'])}; {f(r['s50'])}/{f(r['s80'])}")(by[(h,) + c])
                if (h,) + c in by else "-" for h in heads) + " |")
    # Table 3 ordering
    nb = {(r["design"], r["S"], r["K"], r["rho"]): r for r in null["rows"]} if null else {}
    t3 = {}
    designs = sorted({r["design"] for r in rows})
    md.append("\n**Table 3: ordering. Better (1.0 vs 0.7) / clone and worse (0.5 vs 0.7) / clone pass ratios, by 250 and by 500 sessions (rates in percent in brackets)**\n")
    md.append("| Design | h | K1 c0.5 better/clone | worse/clone | K1 c0.9 better/clone | worse/clone | K5 c0.5 better/clone | worse/clone | K5 c0.9 better/clone | worse/clone |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")

    def ratio(a, b):
        return None if b == 0 else a / b
    for d in designs:
        for h in (250, 500):
            cellsout = []
            for K in (1, 5):
                for rho in (0.5, 0.9):
                    for cand in (1.0, 0.5):
                        r = by.get((d, cand, 0.7, K, rho))
                        if r is None:
                            cellsout.append("-"); continue
                        if K == 1:
                            cl = nb.get((d, 0.7, 1, rho))
                            a, b = r[f"P_edge_by_{h}"], (cl[f"P_by_{h}"] if cl else None)
                        else:
                            a, b = r[f"P_first_edge_by_{h}"], r[f"P_first_noedge_by_{h}"] / 4
                        q = None if b in (None, 0) else a / b
                        t3[f"{d}|h={h}|K={K}|rho={rho}|cand={cand}"] = [a, b, q]
                        cellsout.append("n/a (0/0)" if q is None and a == 0 else ("inf" if q is None else f"{q:.2f} ({100 * a:.1f}/{100 * b:.1f})"))
            md.append(f"| {d} | {h} | " + " | ".join(cellsout) + " |")
    res["table3_ordering"] = t3

sweep = J("res_sweep.json")
floor = J("floor.json")
if sweep:
    rows = sweep["rows"]
    by = {(r["design"], r["inc"], r["rho"], r["lead"]): r for r in rows}
    designs = sorted({r["design"] for r in rows})
    leads = sorted({r["lead"] for r in rows})
    t4 = {}

    def smallest(d, inc, rho, h):
        prev = None
        best = 0
        for L in leads:
            p = by[(d, inc, rho, L)][f"P_by_{h}"]
            best = max(best, p)
            if p >= 0.8:
                if prev is None:
                    return round(L, 2), best
                L0, p0 = prev
                return round(L0 + (0.8 - p0) / (p - p0) * (L - L0), 2), best
            prev = (L, p)
        return None, best
    for d in designs:
        for inc in (0.0, 0.7):
            for rho in (0.0, 0.5, 0.9):
                for h in (252, 504, 1260):
                    t4[f"{d}|inc={inc}|rho={rho}|h={h}"] = smallest(d, inc, rho, h)
    res["table4_smallest_lead"] = t4
    md.append("\n**Table 4: smallest true yearly Sharpe lead passing in 80% of paths within 252 / 504 / 1,260 sessions (K = 1; m = K is m = 1). 'none x' = never on the grid (best rate x%). Last column: ratio to the fixed-sample floor (Table 7) at corr. 0.5, within 504**\n")
    md.append("| Design | in force 0, c0 | 0, c0.5 | 0, c0.9 | 0.7, c0 | 0.7, c0.5 | 0.7, c0.9 | / floor (0.7, c0.5, 504) |")
    md.append("|---|---|---|---|---|---|---|---|")
    for d in designs:
        cl = []
        for inc in (0.0, 0.7):
            for rho in (0.0, 0.5, 0.9):
                cl.append(" / ".join((f"{t4[f'{d}|inc={inc}|rho={rho}|h={h}'][0]}" if t4[f'{d}|inc={inc}|rho={rho}|h={h}'][0] is not None
                                      else f"none {100 * t4[f'{d}|inc={inc}|rho={rho}|h={h}'][1]:.0f}") for h in (252, 504, 1260)))
        m = 168 if "m=168" in d or "N=168" in d else 1
        v = t4[f"{d}|inc=0.7|rho=0.5|h=504"][0]
        fl = floor[f"inc=0.7|n=504|rho=0.5|m={m}"] if floor else None
        cl.append("-" if v is None or fl is None else f"{v / fl:.2f}")
        md.append(f"| {d} | " + " | ".join(cl) + " |")

if floor:
    md.append("\n**Table 7: fixed-sample floor, smallest yearly Sharpe lead detectable with 80% power at one look (rule in force at Sharpe 0; at 0.7 in brackets)**\n")
    md.append("| n sessions | corr. 0, m=1 | m=168 | corr. 0.5, m=1 | m=168 | corr. 0.9, m=1 | m=168 | corr. 0.99, m=1 | m=168 |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for n in (252, 504, 1260, 2520):
        md.append(f"| {n:,} | " + " | ".join(f"{floor[f'inc=0.0|n={n}|rho={rho}|m={m}']:.2f} ({floor[f'inc=0.7|n={n}|rho={rho}|m={m}']:.2f})"
                                          for rho in (0.0, 0.5, 0.9, 0.99) for m in (1, 168)) + " |")

rob = J("res_robust.json")
if rob:
    res["table5_robust"] = rob["rows"]
gam = J("res_gaming.json")
if gam:
    res["table6_gaming"] = gam
for f in ("bounds_size.json", "check.json", "repro.json", "floor.json", "msprt_size.json"):
    if J(f):
        res[f.replace(".json", "")] = J(f)
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1)
open(os.path.join(HERE, "tables.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md)[:3000])
