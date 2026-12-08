import json, collections
N = json.load(open('stage_null.json'))
d = {(r['design'], r['params'], r['cell']['true_sharpe_all'], r['cell']['K'], r['cell']['rho'], r['horizon']): r['value'] for r in N}
cells = [(0.0,1,0.5),(0.0,1,0.99),(0.0,5,0.5),(0.0,5,0.9),(0.0,20,0.5),(0.0,20,0.99),(0.7,1,0.5),(0.7,1,0.999),(0.7,5,0.9),(0.7,5,0.999),(0.7,20,0.5),(0.7,20,0.9),(0.7,20,0.99)]
allc = sorted({(k[2],k[3],k[4]) for k in d})
blocks = [
 [("B0","N=K+1"),("B0","N=168"),("B1","m=K"),("B1","m=168"),("B9","post>=0.95"),("B9","post>=0.99")],
 [("B2","H=252|m=K"),("B2","H=504|m=K"),("B2","H=504|m=168"),("B4","L=252|m=K"),("B4","L=504|m=K"),("B4","L=504|m=168"),("B8","NW5|H=504|m=K")],
 [("B5","lead=0.5|m=K"),("B5","lead=1.0|m=K"),("B5","lead=1.0|m=168"),("B7a","d=0.2|B2 H=504|m=K"),("B7a","d=0.5|B2 H=504|m=K"),("B7a","d=0.5|B2 H=504|m=168")],
]
def g(a,b,c,h):
    if b=="N=K+1": b=f"N={c[1]+1}"
    return d[(a,b)+c+(h,)]
out=[]
for bl in blocks:
    out.append("| Sharpe,K,corr | "+" | ".join(f"{a} {b}" for a,b in bl)+" |"); out.append("|"+"---|"*(1+len(bl)))
    for c in cells:
        out.append(f"| {c[0]},{c[1]},{c[2]} | "+" | ".join(f"{100*g(a,b,c,500):.1f}/{100*g(a,b,c,1000):.1f}" for a,b in bl)+" |")
    out.append("| worst of 26 cells | "+" | ".join(f"{100*max(g(a,b,c,500) for c in allc):.1f}/{100*max(g(a,b,c,1000) for c in allc):.1f}" for a,b in bl)+" |")
    out.append("")
# table 5 robust
Rb = json.load(open('stage_robust.json'))
r = {(x['measure'],x['design'],x['params'],x['cell']['process'],x['horizon']): x['value'] for x in Rb}
procs=['normal','t','garch','ar+0.1','ar-0.1']
out.append("TABLE 5 (by 1000 sessions, %): no-edge any-change (K=5, corr 0.9, shared Sharpe 0.7) / edge passes (1.0 v 0.7, K=1, corr 0.9)")
out.append("| design | normal | t(4) | GARCH | AR +0.1 | AR -0.1 |"); out.append("|---|---|---|---|---|---|")
for a,b in [("B0","N=6|N=2"),("B1","m=K"),("B1","m=168"),("B2","H=252|m=K"),("B2","H=504|m=K"),("B2","H=504|m=168"),("B4","L=252|m=K"),("B4","L=504|m=K"),("B5","lead=0.5|m=K"),("B5","lead=1.0|m=K"),("B5","lead=1.0|m=168"),("B7a","d=0.5|B2 H=504|m=K"),("B8","NW5|H=504|m=K"),("B9","post>=0.95"),("B9","post>=0.99")]:
    if a=="B0": pn,pp="N=6","N=2"
    else: pn=pp=b
    out.append(f"| {a} {b} | "+" | ".join(f"{100*r[('robust_null',a,pn,p,1000)]:.1f} / {100*r[('robust_power',a,pp,p,1000)]:.1f}" for p in procs)+" |")
open('final_tables.md','w').write("\n".join(out)); print("\n".join(out))
