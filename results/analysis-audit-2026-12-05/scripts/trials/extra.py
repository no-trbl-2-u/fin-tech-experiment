import json, math, sys
sys.argv=['x']
exec(open('analyze.py').read().split("# CSCV")[0].replace('print(','(lambda *a,**k:None)('))
import itertools
M=[x['r'] for x in U]; n=len(M)
def corr(a,b):
    ma,mb=mean(a),mean(b);sa=sd(a);sb=sd(b);return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(len(a)-1)/(sa*sb)
cs=[corr(M[i],M[j]) for i in range(n) for j in range(i+1,n)]
rho=mean(cs); print("avg pairwise corr",rho,"min",min(cs),"max",max(cs))
neff=rho+(1-rho)*n; print("N_eff(34)",neff)
for N,l in ((neff,'neff34'),(rho+(1-rho)*154,'neff154')):
    e=emax(var,max(N,2)); print(l,N,"emaxann",e*ann,"DSR",psr(st,e,T,g3,g4))
spy=[x for x in main if x['exp']=='0010' and x['c']['symbol']=='QQQ' and x['c']['strategy']=='buyhold' and x['c']['cost_multiplier']==1][0]
print("PSR vs QQQ hold",psr(st,sr(spy['r']),T,g3,g4))
# SPY sharpe
sp=[x for x in main if x['exp']=='0008' and x['c']['strategy']=='buyhold' and x['c']['cost_multiplier']==1][0]
print("SPY hold SR",sr(sp['r'])*ann,"PSR vs SPY",psr(st,sr(sp['r']),T,g3,g4))
# rank of target
rk=sorted(S,reverse=True).index(st)+1; print("rank",rk,"of",len(S))
# histogram annual SR 0.1 bins
import collections
h=collections.Counter(round(math.floor(s*ann*10)/10,1) for s in S); print(sorted(h.items()))
# targets with SE of SR
se=math.sqrt((1-g3*st+(g4-1)/4*st*st)/(T-1))*ann; print("SE annual SR",se)
# CI 95
print("95% CI",st*ann-1.96*se,st*ann+1.96*se)
# breakeven N for DSR=0.95
for N in range(2,2000):
    if psr(st,emax(var,N),T,g3,g4)<0.95: print("DSR<0.95 first at N=",N);break
# variance excluding obviously-poor? sensitivity: var from top half
