import json, math, itertools, sys
from statistics import NormalDist
ND=NormalDist(); EU=0.5772156649015329
d=json.load(open('/tmp/claude-0/s/334031442525/scratchpad/audit/trials/work/curves_all.json'))
LIM="2024-12-02"
def rets(v): return [v[i+1]/v[i]-1 for i in range(len(v)-1)]
def mean(x): return sum(x)/len(x)
def sd(x):
    m=mean(x); return math.sqrt(sum((v-m)**2 for v in x)/(len(x)-1))
def sr(r): s=sd(r); return mean(r)/s if s>0 else 0
def sk(r):
    m=mean(r);n=len(r);m2=sum((v-m)**2 for v in r)/n;m3=sum((v-m)**3 for v in r)/n;m4=sum((v-m)**4 for v in r)/n
    return m3/m2**1.5, m4/m2**2
def psr(s,s0,T,g3,g4): return ND.cdf((s-s0)*math.sqrt(T-1)/math.sqrt(1-g3*s+(g4-1)/4*s*s))
def emax(var,n): return math.sqrt(var)*((1-EU)*ND.inv_cdf(1-1/n)+EU*ND.inv_cdf(1-1/(n*math.e)))
def key(c): return (c['symbol'],c['strategy'],c.get('months'),c.get('weeks'),c.get('vol_target'),c.get('out'))
def lab(c):
    s=c['strategy'];p=c.get('months') or c.get('weeks')
    return f"{c['symbol']} {s}{p or ''}"+(f"+vt{round(c['vol_target']*100)}" if c.get('vol_target') else '')+(f">{c['out']}" if c.get('out') else '')+f" x{c['cost_multiplier']}"
rows=[]
for exp,rs in d.items():
    for r in rs:
        assert max(r['dates'])<=LIM or exp in('0015','0016') and max(r['dates'])<="2015-12-31"
        rows.append(dict(exp=exp,c=r['combo'],match=r['match'],dates=r['dates'],r=rets(r['eq']),m=r['metrics']))
print("total rerun rows",len(rows), "matching stored",sum(x['match'] for x in rows))
# count by source
from collections import Counter
print(Counter(x['exp'] for x in rows))
print("distinct (symbol,strategy,params,out) ignoring cost mult, all grids:",len({key(x['c']) for x in rows}))
print("distinct incl window (exp group):",len({(key(x['c']),x['dates'][0]) for x in rows}))
# main-window set: start 2016-01-04, cost mult 1, matched/reproducible
main=[x for x in rows if x['dates'][0]=="2016-01-04" and x['dates'][-1]==LIM]
print("main-window rows",len(main),Counter(x['exp'] for x in main))
cm1=[x for x in main if x['c']['cost_multiplier']==1 and x['match']]
uniq={}
for x in cm1: uniq.setdefault(key(x['c']),x)
U=list(uniq.values())
print("unique reproducible cm1 main-window rules",len(U))
D=U[0]['dates']; assert all(x['dates']==D for x in U); T=len(U[0]['r'])
S=[sr(x['r']) for x in U]
ann=math.sqrt(252)
for x,s in sorted(zip(U,S),key=lambda t:-t[1])[:12]: print(f"  {x['exp']} {lab(x['c'])} SR {s*ann:.3f}")
var=sd(S)**2
print("T",T,"var daily SR",var,"sd annual SR",math.sqrt(var)*ann, "mean annual SR",mean(S)*ann)
# target rule: 0014 QQQ buyhold vt15
tg=[x for x in main if x['exp']=='0014' and x['c']['symbol']=='QQQ' and x['c']['strategy']=='buyhold' and x['c'].get('vol_target')==0.15][0]
st=sr(tg['r']); g3,g4=sk(tg['r'])
best=max(zip(U,S),key=lambda t:t[1])
print("TARGET",lab(tg['c']),"SR ann",st*ann,"skew",g3,"kurt",g4,"excess",g4-3,"T",len(tg['r']),"match",tg['match'],"total_ret",tg['m']['total_return'])
print("BEST by SR among unique", lab(best[0]['c']), best[1]*ann, best[0]['exp'])
res={"T":T,"var":var,"target":{"sr_ann":st*ann,"skew":g3,"kurt":g4}}
for N in (len(U),30,60,100,154,200,300):
    e=emax(var,N); res[f"N{N}"]={"emax_ann":e*ann,"dsr":psr(st,e,T,g3,g4)}
    print(f"N={N}: E[maxSR]ann {e*ann:.3f} DSR {psr(st,e,T,g3,g4):.4f}")
print("PSR>0",psr(st,0,T,g3,g4))
# benchmarks
for x in main:
    if x['exp']=='0010' and x['c']['strategy']=='buyhold' and x['c']['cost_multiplier']==1: print("buyhold",x['c']['symbol'],sr(x['r'])*ann)
# sensitivity: var from all main-window rows incl cost mult
S2=[sr(x['r']) for x in main if x['match']]
print("var incl cm variants n=",len(S2),sd(S2)**2, "DSR N=154:",psr(st,emax(sd(S2)**2,154),T,g3,g4))
# also stored-metric-only: no sharpe. 
# CSCV
def cscv(M,S=16):
    n,T=len(M),len(M[0]);L=T//S;off=T-L*S
    st_=[[(sum(r[off+b*L:off+(b+1)*L]),sum(v*v for v in r[off+b*L:off+(b+1)*L])) for b in range(S)] for r in M]
    def s_(i,bl):
        m=len(bl)*L;a=sum(st_[i][b][0] for b in bl);q=sum(st_[i][b][1] for b in bl);v=(q-a*a/m)/(m-1);return (a/m)/math.sqrt(v) if v>0 else 0
    lg=[];rk_best=[]
    for ins in itertools.combinations(range(S),S//2):
        oos=[b for b in range(S) if b not in ins]
        si=[s_(i,ins) for i in range(n)];b=max(range(n),key=lambda i:si[i])
        so=[s_(i,oos) for i in range(n)]
        lo=sum(1 for v in so if v<so[b]);ti=sum(1 for v in so if v==so[b]);rank=lo+(ti+1)/2;w=rank/(n+1)
        lg.append(math.log(w/(1-w)));rk_best.append((so[b]*ann, so[b]>0))
    return {"n":n,"pbo":sum(v<0 for v in lg)/len(lg),"pbo_le0":sum(v<=0 for v in lg)/len(lg),"median_logit":sorted(lg)[len(lg)//2],"combos":len(lg),"L":L,"off":off,"oos_loss_prob":sum(1 for _,p in rk_best if not p)/len(rk_best),"mean_oos_sr_of_is_best":mean([s for s,_ in rk_best])}
M=[x['r'] for x in U]
res['cscv_unique_cm1']=cscv(M); print("CSCV unique cm1",res['cscv_unique_cm1'])
# drop duplicates of identical return series
seen=set();M2=[]
for r in M:
    t=tuple(r)
    if t not in seen: seen.add(t);M2.append(r)
print("unique return series",len(M2)); res['cscv_dedup']=cscv(M2); print(res['cscv_dedup'])
# incl all cost multipliers reproducible
M3=[x['r'] for x in main if x['match']]
res['cscv_all_main']=cscv(M3); print("incl cm variants n",len(M3),res['cscv_all_main'])
# only candidates ever (exclude intentionally non-viable) -> 0010/0013/0014/0008/0006 
# subset: QQQ/SPY only
# 0016 pre-2016 check
for x in rows:
    if x['exp']=='0016': print("0016",lab(x['c']),"SR",sr(x['r'])*ann,"T",len(x['r']),x['dates'][0],x['dates'][-1],x['match'])
res['sharpes']=sorted([s*ann for s in S])
res['unique_labels']=[(x['exp'],lab(x['c']),s*ann) for x,s in zip(U,S)]
json.dump(res,open('results.json','w'),indent=1)
