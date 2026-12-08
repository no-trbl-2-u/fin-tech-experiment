import math
from engine import options as opt
exec(open('docs/experiments/analysis-engine-audit-2026-12-08/proofs/s6-opus/opt_check.py').read().split('== American')[0].split('print("== Hull')[0])
def crr(right,S,K,T,r,v,n,american,q=0.0):
    dt=T/n; u=math.exp(v*math.sqrt(dt)); d=1/u; p=(math.exp((r-q)*dt)-d)/(u-d); df=math.exp(-r*dt)
    pay=lambda s: max(s-K,0) if right=="C" else max(K-s,0)
    vals=[pay(S*u**j*d**(n-j)) for j in range(n+1)]
    for i in range(n-1,-1,-1):
        vals=[df*(p*vals[j+1]+(1-p)*vals[j]) for j in range(i+1)]
        if american: vals=[max(vals[j], pay(S*u**j*d**(i-j))) for j in range(i+1)]
    return vals[0]
T=45/365
for r in (0.05,0.0):
  for right,K in (("P",500),("P",520),("C",500),("C",480)):
    e=crr(right,500,K,T,r,.15,1200,False,.013); am=crr(right,500,K,T,r,.15,1200,True,.013)
    code=opt.bs_price(right,500,K,T,r,.15)
    print(f"r={r} {right} K={K} euro_q={e:.4f} amer_q={am:.4f} early-ex prem={100*(am-e)/e:.2f}% code(no q,euro)={code:.4f} code vs amer_q={100*(code-am)/am:.2f}%")
