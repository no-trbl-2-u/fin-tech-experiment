"""Markdown tables and results.json from the round-2 result files."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
L = lambda f: json.load(open(os.path.join(H, f))) if os.path.exists(os.path.join(H, f)) else None
pc = lambda v: "" if v is None else f"{100*v:.1f}"
out = []
NAMES = ["B0", "B1", "F1a", "F1b", "F2a", "F2b", "F3a", "F3b", "F4a", "F4b"]
r1 = L("res1.json")
if r1:
    out.append("### Item 1a no edge: changes per path by 500 / by 1,260 (mean; % of paths with 0 / 1 / 2 / 3+)")
    for row in [r for r in r1["rows"] if r["edge"] is None]:
        pass
    cells = sorted(set((r["K"], r["rho"]) for r in r1["rows"] if r["edge"] is None))
    for K, rho in cells:
        out.append(f"\nK {K}, corr. {rho}\n\n| Design | mean by 500 | 0/1/2/3+ by 500 | mean by 1,260 | 0/1/2/3+ by 1,260 |\n|---|---|---|---|---|")
        for nm in NAMES:
            r = [x for x in r1["rows"] if x["design"] == nm and x["K"] == K and x["rho"] == rho and x["edge"] is None][0]
            f = lambda h: " / ".join(pc(r[f"share_{j}_by_{h}"]) for j in ("0", "1", "2", "3plus"))
            out.append(f"| {nm} | {r['mean_changes_by_500']:.3f} | {f(500)} | {r['mean_changes_by_1260']:.3f} | {f(1260)} |")
    out.append("\n### Item 1b one edge (K 5): % of sessions on the best rule (to 500; to 1,260) / % of paths ending on it (at 500; at 1,260) / mean changes by 1,260")
    out.append("\n| Design | " + " | ".join(f"{e} vs 0.7, c{rho}" for e in (1.2, 2.0) for rho in (0.5, 0.9)) + " |\n|---|---|---|---|---|")
    for nm in NAMES:
        cs = []
        for e in (1.2, 2.0):
            for rho in (0.5, 0.9):
                r = [x for x in r1["rows"] if x["design"] == nm and x["edge"] == e and x["rho"] == rho][0]
                cs.append(f"{pc(r['share_sessions_on_best_by_500'])}; {pc(r['share_sessions_on_best'])} / {pc(r['share_paths_end_on_best_at_500'])}; {pc(r['share_paths_end_on_best'])} / {r['mean_changes_by_1260']:.2f}")
        out.append(f"| {nm} | " + " | ".join(cs) + " |")
    out.append("\n### Item 4 cost of changing, no edge, K 5, corr. 0.9, Sharpe 0.7 (1,260 sessions)\n\n| Design | mean changes in 1,260 | % a year lost | $ a year on $2,000 |\n|---|---|---|---|")
    for nm in NAMES:
        r = [x for x in r1["rows"] if x["design"] == nm and x["K"] == 5 and x["rho"] == 0.9 and x["edge"] is None][0]
        out.append(f"| {nm} | {r['mean_changes_by_1260']:.3f} | {r['cost_pct_per_year']:.4f} | {r['cost_dollars_per_year']:.2f} |")
    out.append("\nOther no-edge cells, $ a year: " + "; ".join(
        f"K{K} c{rho}: " + ", ".join(f"{x['design']} {x['cost_dollars_per_year']:.2f}" for x in r1["rows"] if x["K"] == K and x["rho"] == rho and x["edge"] is None)
        for K, rho in cells))
for sc in ("a", "b"):
    r2 = L(f"res2_{sc}.json")
    if not r2:
        continue
    out.append(f"\n### Item 2 growing registry, scoring ({sc}): % of paths with any change by 500 / by 1,260 (mean changes by 1,260)\n\n| Design | m (i) 5 fixed | m (ii) challengers at the look | m (iii) 168 |\n|---|---|---|---|")
    for nm in NAMES:
        cs = []
        for mr in ("i", "ii", "iii"):
            r = [x for x in r2["rows"] if x["design"] == nm and x["m_reading"] == mr][0]
            cs.append(f"{pc(r['any_by_500'])} / {pc(r['any_by_1260'])} ({r['mean_changes_by_1260']:.2f})")
        out.append(f"| {nm} | " + " | ".join(cs) + " |")
r3 = L("res3_3.json")
if r3:
    out.append("\n### Item 3 an edge that does not last (K 1): pass by 250 / 500 / 1,260 (%); mean realised yearly Sharpe lead in the 250 sessions after the change; % of passes after session 121")
    cells = sorted(set((r["lead_after_120"], r["rho"]) for r in r3["rows"]), reverse=True)
    out.append("\n| Design | " + " | ".join(f"lead 2.0 then {l:+.1f}, c{rho}" for l, rho in cells) + " |\n|---|---|---|---|---|")
    for nm in ("B0", "B1", "F1", "F2", "F3", "F4"):
        cs = []
        for l, rho in cells:
            r = [x for x in r3["rows"] if x["design"] == nm and x["lead_after_120"] == l and x["rho"] == rho][0]
            ml = "n/a" if r["mean_realised_lead_250_after"] is None else f"{r['mean_realised_lead_250_after']:+.2f}"
            la = "n/a" if r["share_of_passes_after_session_120"] is None else pc(r["share_of_passes_after_session_120"])
            cs.append(f"{pc(r['pass_by_250'])}/{pc(r['pass_by_500'])}/{pc(r['pass_by_1260'])}; {ml}; {la}")
        out.append(f"| {nm} | " + " | ".join(cs) + " |")
for item, title in (("5", "Item 5 near-cash conditions (K 1): pass by 250 / 500 / 1,260 (%)"), ("6", "Item 6 attacks, no true edge: pass by 250 / 500 / 1,260 (%)")):
    r = L(f"res3_{item}.json")
    if not r:
        continue
    des = list(dict.fromkeys(x["design"] for x in r["rows"]))
    cl = list(dict.fromkeys(x["cell"] for x in r["rows"]))
    out.append(f"\n### {title}\n\n| Cell | " + " | ".join(des) + " |\n" + "|---" * (len(des) + 1) + "|")
    for c in cl:
        cs = []
        for d in des:
            x = [y for y in r["rows"] if y["cell"] == c and y["design"] == d][0]
            cs.append(f"{pc(x['pass_by_250'])}/{pc(x['pass_by_500'])}/{pc(x['pass_by_1260'])}")
        out.append(f"| {c} | " + " | ".join(cs) + " |")
open(os.path.join(H, "tables.md"), "w").write("\n".join(out) + "\n")
res = {k: L(f) for k, f in (("check_vs_round1", "check.json"), ("check_slow", "check_slow.json"), ("check_b0", "check_b0.json"),
                             ("item1_item4", "res1.json"), ("item2_a", "res2_a.json"), ("item2_b", "res2_b.json"),
                             ("item3", "res3_3.json"), ("item5", "res3_5.json"), ("item6", "res3_6.json"),
                             ("bound_size_extra", "bounds_size_extra.json"))}
json.dump(res, open(os.path.join(H, "results.json"), "w"), indent=1)
print("\n".join(out))
