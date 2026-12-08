import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
import json,re,math,collections,csv
BD=(_BD)
exec(open('compile.py').read().split('# ---------------- Table 1')[0])  # reuse loaders and canon
B4={}
for r in B_sweepleads:
    v=r['smallest_lead_80pct']; B4[(b_full(r['design'],r['params']),r['inc_sharpe'],r['rho'],r['horizon'])]=None if isinstance(v,str) else v
curA=collections.defaultdict(dict); curB=collections.defaultdict(dict)
for r in A_sweep:
    for h in (252,504,1260):
        curA[(r['design'],r['inc'],r['rho'],h)][r['lead']]=r[f'P_by_{h}']
for r in B['records']:
    if r['stage']=='sweep':
        c=r['cell']; curB[(b_full(r['design'],r['params']),c['inc_sharpe'],c['rho'],r['horizon'])][c['lead']]=r['value']
def at(cur,L):
    xs=sorted(cur)
    if L<=xs[0]: return cur[xs[0]]
    for x0,x1 in zip(xs,xs[1:]):
        if x0<=L<=x1: return cur[x0]+(cur[x1]-cur[x0])*(L-x0)/(x1-x0)
    return cur[xs[-1]]
out=[]
for k,(la,best) in A['table4_smallest_lead'].items():
    m=re.match(r'(.*)\|inc=([\d.]+)\|rho=([\d.]+)\|h=(\d+)',k); d,inc,rho,h=m.group(1),float(m.group(2)),float(m.group(3)),int(m.group(4))
    key=(d,inc,rho,h)
    if key not in B4: continue
    lb=B4[key]
    if key not in curA or key not in curB: continue
    pts=[x for x in (la,lb) if x is not None]
    if not pts:
        pts=[6.0]   # both none: compare at top of grid
    zs=[]
    for L in pts:
        pa,pb=at(curA[key],L),at(curB[key],L)
        pbar=(pa+pb)/2; se=math.sqrt(max(pbar*(1-pbar),1e-9)*(2/2000))
        zs.append((pa-pb)/se)
    z=max(zs,key=abs)
    out.append((d,inc,rho,h,la,lb,z))
print(len(out),'pairs; |z|>3:',sum(abs(o[-1])>3 for o in out),'; both none:',sum(o[4] is None and o[5] is None for o in out),'; one none:',sum((o[4] is None)!=(o[5] is None) for o in out))
mx=max(out,key=lambda o:abs(o[-1])); print('max',mx)
for o in out:
    if abs(o[-1])>3 or ((o[4] is None)!=(o[5] is None)): print(o)
import statistics as st
gaps=[abs(o[4]-o[5]) for o in out if o[4] is not None and o[5] is not None]; print('abs lead gap median/max',st.median(gaps),max(gaps))
rel=[abs(o[4]-o[5])/o[5] for o in out if o[4] is not None and o[5] is not None]; print('rel gap median/max',st.median(rel),max(rel))
json.dump(out,open('t4lead.json','w'))
