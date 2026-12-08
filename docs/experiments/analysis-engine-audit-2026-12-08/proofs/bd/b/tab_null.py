import json, collections
R = json.load(open('stage_null.json'))
d = {}
for r in R:
    c = r['cell']
    d[(r['design'], r['params'], c['true_sharpe_all'], c['K'], c['rho'], r['horizon'])] = r['value']
cellsl = sorted({(k[2], k[3], k[4]) for k in d})
def col(des, par):  # by K naming
    return des, par
groups = [
 [("B0","N=K+1"),("B0","N=168"),("B1","m=K"),("B1","m=168"),("B9","post>=0.95"),("B9","post>=0.99")],
 [("B2","H=252|m=K"),("B2","H=252|m=168"),("B2","H=504|m=K"),("B2","H=504|m=168"),("B4","L=252|m=K"),("B4","L=252|m=168"),("B4","L=504|m=K"),("B4","L=504|m=168")],
 [("B5","lead=0.5|m=K"),("B5","lead=0.5|m=168"),("B5","lead=1.0|m=K"),("B5","lead=1.0|m=168"),("B7a","d=0.2|B2 H=504|m=K"),("B7a","d=0.5|B2 H=504|m=K"),("B8","NW5|H=504|m=K"),("B8","NW5|H=504|m=168")],
]
def get(des, par, S, K, rho, h):
    if par == "N=K+1": par = f"N={K+1}"
    return d.get((des, par, S, K, rho, h))
out = []
for g in groups:
    out.append("| Sharpe | K | corr | " + " | ".join(f"{a} {b}" for a, b in g) + " |")
    out.append("|" + "---|" * (3 + len(g)))
    for S, K, rho in cellsl:
        row = []
        for a, b in g:
            x, y = get(a, b, S, K, rho, 500), get(a, b, S, K, rho, 1000)
            row.append(f"{100*x:.1f}/{100*y:.1f}")
        out.append(f"| {S} | {K} | {rho} | " + " | ".join(row) + " |")
    out.append("")
open("table1.md", "w").write("\n".join(out))
print("\n".join(out[:34]))
