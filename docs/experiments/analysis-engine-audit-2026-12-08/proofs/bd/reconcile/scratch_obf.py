import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
"""From-scratch check: OBF-type (Lan-DeMets) boundary, one-sided overall alpha 0.05, looks at n=59..503 returns (sessions 60..504),
information t=n/503. Own boundary solver (Armitage-McPherson-Rowe on a grid of the walk S_n), then 200,000 pure N(0,1) random walks."""
import math, json, numpy as np, time
def Phi(x): return 0.5*math.erfc(-x/math.sqrt(2))
def qn(p):
    lo,hi=-12.0,12.0
    for _ in range(200):
        mid=(lo+hi)/2
        if Phi(mid)<p: lo=mid
        else: hi=mid
    return (lo+hi)/2
alpha=0.05; N0,N1=59,503
za2=qn(1-alpha/2)
ns=np.arange(N0,N1+1); t=ns/N1
cum=np.array([2-2*Phi(za2/math.sqrt(x)) for x in t])
inc=np.diff(np.concatenate([[0.0],cum]))
h=0.01
grid=np.arange(-150,150+h/2,h)
kk=np.arange(-6.0,6.0+h/2,h); ker=np.exp(-kk*kk/2)/math.sqrt(2*math.pi)*h
# density of S_59 (no looks before 59): N(0,59)
f=np.exp(-grid**2/(2*N0))/math.sqrt(2*math.pi*N0)
crit=[]
t0=time.time()
for i,n in enumerate(ns):
    if i>0: f=np.convolve(f,ker,mode='same')
    tail=np.cumsum((f*h)[::-1])[::-1]       # mass of grid cells >= index
    j=np.searchsorted(-tail,-inc[i])         # first index with tail<=inc
    # linear interpolation of the cell boundary between grid[j-1] and grid[j]
    lo=tail[j]; hi=tail[j-1]
    c=grid[j]-h/2+h*(hi-inc[i])/(hi-lo) if hi>lo else grid[j]
    f[grid>=c]=0.0
    crit.append(c/math.sqrt(n))
crit=np.array(crit); print('own boundary: first',crit[:2],'last',crit[-2:],'solve s',round(time.time()-t0,1))
theirA=np.array(json.load(open((_BD + '/a/bounds.json')))['OBF|H=504|m=1'])
theirB=np.array(json.load(open((_BD + '/b/bound_m1_H504.json'))))
print('max |own - A|',np.abs(crit-theirA).max(),' max |own - B|',np.abs(crit-theirB).max(),' max |A-B|',np.abs(theirA-theirB).max(), 'lens',len(crit),len(theirA),len(theirB))
rng=np.random.default_rng(2026); tot=0; hit={'own':0,'A':0,'B':0}; B=10000
while tot<200000:
    S=np.cumsum(rng.standard_normal((B,N1)),axis=1)[:,N0-1:N1]    # S_n for n=59..503
    z=S/np.sqrt(ns)[None,:]
    hit['own']+=int((z>=crit).any(1).sum()); hit['A']+=int((z>=theirA).any(1).sum()); hit['B']+=int((z>=theirB).any(1).sum()); tot+=B
for k,v in hit.items():
    p=v/tot; print(f'{k}: overall size {p:.4f} +/- {math.sqrt(p*(1-p)/tot):.4f} over {tot} walks')
