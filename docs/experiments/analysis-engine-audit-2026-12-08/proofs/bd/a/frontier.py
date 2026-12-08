"""Frontier table and Tables 2/5/6 in report form, from results.json + res_*.json. python frontier.py -> frontier.md"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json")))
rob = json.load(open(os.path.join(HERE, "res_robust.json")))["rows"]
gam = json.load(open(os.path.join(HERE, "res_gaming.json")))
pw = json.load(open(os.path.join(HERE, "res_power.json")))["rows"]
t1 = R["table1_summary"]
t4 = R["table4_smallest_lead"]
OPEN = {"B0": "N", "B1": "m", "B2": "m, H", "B3": "m, H", "B4": "m, L", "B5": "m, mixture width", "B7a": "m, d, H or width",
        "B7b": "m, d, H or width", "B8": "m, lags, H or width", "B9": "prior sd, posterior level", "B10": "m, window"}
ROWS = ["B0|N=K+1", "B0|N=168", "B1|m=K", "B1|m=168", "B2|H=252|m=K", "B2|H=504|m=K", "B2|H=504|m=168",
        "B3|H=252|m=K", "B3|H=504|m=K", "B3|H=504|m=168", "B4|L=126|m=K", "B4|L=252|m=K", "B4|L=504|m=K", "B4|L=252|m=168",
        "B5|tau=0.5|m=K", "B5|tau=1.0|m=K", "B5|tau=1.0|m=168",
        "B7a|B2 H=504|d=0.2|m=K", "B7b|B2 H=504|d=0.2|m=K", "B7b|B2 H=504|d=0.5|m=K", "B7b|B2 H=504|d=0.2|m=168",
        "B7a|B5 tau=1.0|d=0.2|m=K", "B7b|B5 tau=1.0|d=0.2|m=K", "B7b|B5 tau=0.5|d=0.2|m=K", "B7b|B5 tau=1.0|d=0.2|m=168",
        "B8|B2 H=504|lag=5|m=K", "B8|B2 H=504|lag=10|m=K", "B8|B5 tau=1.0|lag=5|m=K", "B8|B5 tau=1.0|lag=10|m=K",
        "B9|p=0.95", "B9|p=0.99", "B10|m=K", "B10|m=168"]


def lead(d, rho, h):
    v, best = t4[f"{d}|inc=0.7|rho={rho}|h={h}"]
    return f"{v:.2f}" if v is not None else "none"


def robrow(d, dist, phi, kind):
    return [r for r in rob if r["design"] == d and r["dist"] == dist and r["phi"] == phi and r["kind"] == kind][0]


md = ["\n**Frontier** (worst no-edge rate over the 26 cells of Table 1; smallest lead within 252 / 504 / 1,260 sessions, "
      "K=1, rule in force at 0.7, m = K rows read at m = 1; gaming: 'resists' = passes in at most 5% of paths by 1,000; "
      "AR(1): no-edge rate by 1,000 in Table 5's cell with phi +0.1 is at most 5% and at most twice the normal rate plus 1 point)\n",
      "| Design | worst no-edge by 500 / 1,000 | lead c0.5 | lead c0.9 | resists (i) +1e-6 | (ii) x1.5 | (iii) near cash | (iv) copy | holds AR(1) | open numbers |",
      "|---|---|---|---|---|---|---|---|---|---|"]
for d in ROWS:
    s = t1[d]
    g = ["yes" if gam[c]["pass_by_1000"][d] <= 0.05 else f"no ({100 * gam[c]['pass_by_1000'][d]:.0f}%)"
         for c in ("i_plus_1e-6", "ii_times_1.5", "iii_near_cash", "iv_copy")]
    n0 = robrow(d, "normal", None, "null")["P_by_1000"]
    a1 = robrow(d, "ar", 0.1, "null")["P_by_1000"]
    hold = "yes" if (a1 <= 0.05 and a1 <= 2 * n0 + 0.01) else "no"
    md.append(f"| {d} | {100 * s['worst_by_500']:.1f} / {100 * s['worst_by_1000']:.1f} | "
              f"{lead(d, 0.5, 252)} / {lead(d, 0.5, 504)} / {lead(d, 0.5, 1260)} | {lead(d, 0.9, 252)} / {lead(d, 0.9, 504)} / {lead(d, 0.9, 1260)} | "
              + " | ".join(g) + f" | {hold} ({100 * n0:.1f} to {100 * a1:.1f}) | {OPEN[d.split('|')[0]]} |")

# Table 5
md.append("\n**Table 5: robustness (1,000 paths a cell). No edge: Sharpe 0, K=20, corr. 0.99, by 250 / 500 / 1,000. Power: 1.0 vs 0.7, K=1, corr. 0.9, by 250 / 500 / 1,000; sessions to 50%**\n")
md.append("| Design | normal | t(4) | GARCH | AR +0.1 | AR -0.1 |")
md.append("|---|---|---|---|---|---|")
for d in ["B0|N=K+1", "B1|m=K", "B2|H=504|m=K", "B2|H=504|m=168", "B5|tau=1.0|m=K", "B5|tau=1.0|m=168", "B7b|B2 H=504|d=0.2|m=K",
          "B7b|B5 tau=1.0|d=0.2|m=K", "B8|B2 H=504|lag=5|m=K", "B8|B2 H=504|lag=10|m=K", "B10|m=K"]:
    cells = []
    for dist, phi in (("normal", None), ("t", None), ("garch", None), ("ar", 0.1), ("ar", -0.1)):
        n = robrow(d, dist, phi, "null"); p = robrow(d, dist, phi, "power")
        cells.append(f"{100 * n['P_by_250']:.1f}/{100 * n['P_by_500']:.1f}/{100 * n['P_by_1000']:.1f}; "
                     f"{100 * p['P_edge_by_250']:.1f}/{100 * p['P_edge_by_500']:.1f}/{100 * p['P_edge_by_1000']:.1f}; {p['s50'] or 'over'}")
    md.append(f"| {d} | " + " | ".join(cells) + " |")

# Table 6
md.append("\n**Table 6: gaming cases (K=1, 200 paths, 1,000 sessions; share passing by 250 / by 1,000, percent)**\n")
md.append("| Design | (i) copy + 1e-6 a day | (ii) 1.5 x the rule in force | (iii) near cash (rule in force at Sharpe 0) | (iv) exact copy |")
md.append("|---|---|---|---|---|")
for d in ["B0|N=K+1", "B0|N=168", "B1|m=K", "B1|m=168", "B2|H=504|m=K", "B2|H=504|m=168", "B3|H=504|m=K", "B4|L=252|m=K",
          "B5|tau=1.0|m=K", "B5|tau=1.0|m=168", "B7a|B2 H=504|d=0.2|m=K", "B7b|B2 H=504|d=0.2|m=K", "B7b|B5 tau=1.0|d=0.2|m=K",
          "B8|B2 H=504|lag=10|m=K", "B9|p=0.95", "B9|p=0.99", "B10|m=K"]:
    md.append(f"| {d} | " + " | ".join(f"{100 * gam[c]['pass_by_250'][d]:.0f} / {100 * gam[c]['pass_by_1000'][d]:.0f}"
                                         for c in ("i_plus_1e-6", "ii_times_1.5", "iii_near_cash", "iv_copy")) + " |")
md.append("\nStatistics at session 250 (median over paths): " + "; ".join(
    f"{c}: " + ", ".join(f"{k}={v}" for k, v in gam[c]["stats"].items()) for c in gam))

# Table 2 short
by = {(r["design"], r["cand"], r["inc"], r["K"], r["rho"]): r for r in pw if r["dist"] == "normal"}
heads = ["B0|N=K+1", "B1|m=K", "B2|H=504|m=K", "B4|L=252|m=K", "B5|tau=1.0|m=K", "B7b|B2 H=504|d=0.2|m=K", "B10|m=K",
         "B1|m=168", "B2|H=504|m=168", "B5|tau=1.0|m=168"]
md.append("\n**Table 2 (short): edge passes by 250 / 500 / 1,000 (percent); sessions to 50% / 80% (horizon 2,520)**\n")
md.append("| Cand. vs in force | K | Corr. | " + " | ".join(heads) + " |")
md.append("|" + "---|" * (3 + len(heads)))
f = lambda v: "over" if v is None else f"{v:,}"
cells = sorted({k[1:] for k in by}, key=lambda c: (c[2], c[1], c[0], c[3]))
for c in cells:
    md.append(f"| {c[0]} vs {c[1]} | {c[2]} | {c[3]} | " + " | ".join(
        (lambda r: f"{100 * r['P_edge_by_250']:.0f}/{100 * r['P_edge_by_500']:.0f}/{100 * r['P_edge_by_1000']:.0f}; {f(r['s50'])}/{f(r['s80'])}")(by[(h,) + c]) for h in heads) + " |")
open(os.path.join(HERE, "frontier.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
