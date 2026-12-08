import random, math
from datetime import date, timedelta
from engine import regime, grid
from engine.montecarlo import replay
rng=random.Random(2)
# regime: tags must not depend on future values
d0=date(2020,1,1); vals=[100.0]
for i in range(80): vals.append(vals[-1]*(1+rng.gauss(0,0.02)))
curve=[[d0+timedelta(i),v] for i,v in enumerate(vals)]
t1=regime.tags(curve)
c2=[[d,v] for d,v in curve[:50]]+[[d,v*(3 if i%2 else 0.3)] for i,(d,v) in enumerate(curve[50:])]
t2=regime.tags(c2)
print("regime tags 0..49 unchanged by future edits:", t1[:50]==t2[:50])
print("first known index:", next(i for i,(d,t) in enumerate(t1) if t!='unknown'), "(doc: known from TREND_DAYS=20 closes, i.e. index 19)")
# vol check by hand at i=40
i=40; rets=[vals[j]/vals[j-1]-1 for j in range(21,41)]
m=sum(rets)/20; sd=math.sqrt(sum((r-m)**2 for r in rets)/19)*math.sqrt(252)
tr='up' if vals[40]>=sum(vals[21:41])/20 else 'down'
print("tag i=40 hand vs code:", f"{tr}-{'volatile' if sd>=0.2 else 'calm'}", t1[40][1])
# episodes: hand case
c=[["a",100],["b",90],["c",95],["d",101],["e",99.5],["f",80],["g",85]]
print("episodes:", regime.episodes(c,[]))
# grid verdict
print(grid.verdict({"total_return":0.1,"max_drawdown":0.15,"cvar95":0.01},{"total_return":0.1,"max_drawdown":0.2,"cvar95":0.02}))
print(grid.verdict({"total_return":0.1,"max_drawdown":0.16,"cvar95":0.01},{"total_return":0.1,"max_drawdown":0.2,"cvar95":0.02})["gate_pass"])
# tuning_end_for clamp
spec={"start":date(2018,1,1),"end":date(2026,6,30),"holdout_years":2}
ds=[date(2018,1,1)+timedelta(i) for i in range(365*9)]
print("tuning_end (expect 2024-12-02):", grid.tuning_end_for(spec,ds))
spec={"start":date(2010,1,1),"end":date(2020,2,29),"holdout_years":2}
print("feb29 (expect 2018-02-28):", grid.tuning_end_for(spec,[date(2010,1,1)+timedelta(i) for i in range(4000)]))
# montecarlo spec validation: block 0 / n 0 accepted by load_spec, then replay raises
base={"symbols":["SPY"],"csv":"x.csv","window":{"start":"2010-01-01","end":"2020-01-01"},"strategies":[{"name":"buyhold"}]}
for mc in ({"block":0},{"n":0},{"n":30000}):
    s=grid.load_spec({**base,"montecarlo":mc})
    try: replay([1,1.1,1.2,1.1]*10,[1,1.05,1.1,1.0]*10,dd_ratio_max=0.75,**s["montecarlo"]); r="ok"
    except ValueError as e: r=f"ValueError: {e}"
    print("load_spec accepted montecarlo", mc, "-> replay", r)
# expand count
s=grid.load_spec({**base,"symbols":["SPY","QQQ"],"csv":{"SPY":"a","QQQ":"b"},"strategies":[{"name":"trend","months":[3,6],"out":"QQQ"}],"dials":{"cost_multiplier":[1,2]}})
print("expand combos (SPY>QQQ only, 2 months x 2 dials = 4):", len(grid.expand(s)))
