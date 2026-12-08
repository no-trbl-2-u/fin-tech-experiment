import json
R = json.load(open('stage_power.json'))
d = {}
for r in R:
    c = r['cell']
    d[(r['design'], r['params'], c['cand_sharpe'], c['inc_sharpe'], c['K'], c['rho'], r['metric'], r['horizon'])] = r['value']
cellsl = sorted({(k[2], k[3], k[4], k[5]) for k in d}, key=lambda x: (x[1], x[0], x[2], x[3]))
cols = [("B0","N=K+1"),("B1","m=K"),("B1","m=168"),("B2","H=504|m=K"),("B2","H=504|m=168"),("B4","L=252|m=K"),("B5","lead=0.5|m=K"),("B5","lead=1.0|m=K"),("B5","lead=1.0|m=168"),("B7a","d=0.5|B2 H=504|m=K"),("B8","NW5|H=504|m=K"),("B9","post>=0.95"),("B9","post>=0.99")]
def g(a, b, c, metric, h):
    cand, inc, K, rho = c
    if b == "N=K+1": b = f"N={K+1}"
    return d.get((a, b, cand, inc, K, rho, metric, h))
def f(x): return "-" if x is None else (f"{x:.0f}" if x>1.5 else f"{100*x:.0f}")
out = []
for name, metric, hs in (("by 500 / by 1000 (% of paths, edge challenger passes)", "P_edge_by", (500, 1000)),):
    out.append("| cand v rule | K | corr | " + " | ".join(f"{a} {b}" for a, b in cols) + " |")
    out.append("|" + "---|" * (3 + len(cols)))
    for c in cellsl:
        out.append(f"| {c[0]} v {c[1]} | {c[2]} | {c[3]} | " + " | ".join(f"{f(g(a,b,c,metric,500))}/{f(g(a,b,c,metric,1000))}" for a, b in cols) + " |")
out.append("")
out.append("Sessions to 80% of paths (edge challenger), horizon 2520; '-' = not reached")
out.append("| cand v rule | K | corr | " + " | ".join(f"{a} {b}" for a, b in cols) + " |")
out.append("|" + "---|" * (3 + len(cols)))
def s(x): return "-" if x is None else str(x)
for c in cellsl:
    out.append(f"| {c[0]} v {c[1]} | {c[2]} | {c[3]} | " + " | ".join(f"{s(g(a,b,c,'sessions_to_50pct',2520))}/{s(g(a,b,c,'sessions_to_80pct',2520))}" for a, b in cols) + " |")
open("table2.md","w").write("\n".join(out)); print("\n".join(out))
