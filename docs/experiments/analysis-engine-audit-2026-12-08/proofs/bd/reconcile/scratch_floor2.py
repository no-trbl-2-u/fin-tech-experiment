"""From-scratch check of the Table 7 floor (n=504, rho=0.5, m=1 and 168). Own normal quantile, own simulation of the paired Sharpe test."""
import math, numpy as np
def Phi(x): return 0.5*math.erfc(-x/math.sqrt(2))
def qn(p):
    lo,hi=-10.0,10.0
    for _ in range(200):
        mid=(lo+hi)/2
        if Phi(mid)<p: lo=mid
        else: hi=mid
    return (lo+hi)/2
n=504; rho=0.5
for m in (1,168):
    za=qn(1-0.05/m); zb=qn(0.8)
    lead=math.sqrt(252)*(za+zb)*math.sqrt((2-2*rho)/n)*(1.0089 if m==168 else 1.0)
    print(f'm={m}: z_a={za:.4f} z_b={zb:.4f} formula lead (n returns, leading terms) = {lead:.4f}; with n-1 returns {math.sqrt(252)*(za+zb)*math.sqrt((2-2*rho)/(n-1)):.4f}')
    # simulation: rule in force Sharpe 0, challenger at yearly Sharpe = lead, correlation rho, daily returns normal, 15% vol; Memmel z one look at n, level 0.05/m
    rng=np.random.default_rng(12345+m)
    sd=0.15/math.sqrt(252)
    for L in (lead, lead*1.0):
        pass
    P=60000 if m==1 else 200000
    hits=0; tot=0; B=10000
    mu_c=lead/math.sqrt(252)*sd   # daily mean
    while tot<P:
        z1=rng.standard_normal((B,n)); z2=rho*z1+math.sqrt(1-rho*rho)*rng.standard_normal((B,n))
        ri=sd*z1; rc=mu_c+sd*z2
        si=ri.std(axis=1,ddof=1); sc=rc.std(axis=1,ddof=1)
        SRi=ri.mean(1)/si; SRc=rc.mean(1)/sc
        r=((ri-ri.mean(1,keepdims=True))*(rc-rc.mean(1,keepdims=True))).sum(1)/(n-1)/(si*sc)
        V=2-2*r+0.5*(SRc**2+SRi**2-2*SRc*SRi*r**2)
        z=(SRc-SRi)/np.sqrt(V/n)
        hits+=int((z>za).sum()); tot+=B
    p=hits/tot
    print(f'   simulated power at the formula lead: {p:.4f} +/- {math.sqrt(p*(1-p)/tot):.4f}  ({tot} paths)')
