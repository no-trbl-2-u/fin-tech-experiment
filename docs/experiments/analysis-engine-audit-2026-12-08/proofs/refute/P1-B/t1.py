import sys, math, random
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, "/home/user/fin-tech-experiment"); sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import forward_sim as fs
from engine.data import Bar
from engine.broker import load_costs
from engine.governor import load_limits
import loop_decision as ld

R="/home/user/fin-tech-experiment/"
limits=load_limits(R+"config/limits.yaml"); costs=load_costs(R+"config/costs.yaml")
random.seed(1)
# synthetic weekday bars from 2026-06-01 to 2027-03-31 (hand-made)
bars=[]; d=date(2026,6,1); p=100.0
while d<=date(2027,3,31):
    if d.weekday()<5:
        p*=1+random.gauss(0.0005,0.01)
        bars.append(Bar("QQQ",d,p,p,p,p,1e6,datetime(d.year,d.month,d.day,21,0,tzinfo=timezone.utc)))
    d+=timedelta(1)
# a rule "added" on day 59: the code never looks at when; end date = day 70 of the forward period
fwd=[b.date for b in bars if b.date>=fs.FORWARD_START]
end=fwd[69]
rule={"symbol":"QQQ","strategy":"buyhold"}
curve,*_=fs._curve(rule,bars,end,limits,costs)
print("curve first date",curve[0].date,"len",len(curve),"end",end)
# evidence with that curve, same as a rule whose first_scored date is day 59 (added late)
cv=[[p.date.isoformat(),p.equity] for p in curve]
bench=cv
def mk(cv):
    return {"benchmark_curve":bench,
      "results":[{"rule":rule,"curve":cv,"fragile":False},
                 {"rule":{"symbol":"QQQ","strategy":"buyhold","vol_target":0.15},"curve":[[a,b*(1+0.0001*i)] for i,(a,b) in enumerate(cv)],"fragile":False}],
      "shadow":{"curve":[[a,b*0.9] for a,b in cv]}}
ev=ld.evidence([],rule,rule,mk(cv),{"n":21,"effective":10})
print({k:(v["ok"],v["value"]) for k,v in ev["limbs"].items()})
# Same rule counted only from its first scoring (day 59 -> 12 sessions)
late=cv[58:]
print("sessions if counted from day 59:",len(late))
