import sys, json, tempfile
sys.dont_write_bytecode=True
R="/home/user/fin-tech-experiment"; sys.path.insert(0,R)
from datetime import date
from engine.backtest import run
from engine.broker import SimBroker, load_costs
from engine.data import SessionClock, load_bars_csv
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.strategies import BuyAndHold, VolTarget
D="/tmp/claude-0/s/334031442525/scratchpad/audit/fills/data"
base=load_costs(R+"/config/costs.yaml"); lim=load_limits(R+"/config/limits.yaml")
for name,csv,st,en,cal in [("QQQ",D+"/qqq.csv",date(2016,1,4),date(2024,12,2),True),("NDX",D+"/ndx_long.csv",date(1986,1,2),date(2015,12,31),False)]:
    bars=load_bars_csv(csv,symbol="QQQ",clock=None if cal else SessionClock(use_calendar=False,asset_class="us_equity"))
    with tempfile.TemporaryDirectory() as t:
        led=Ledger(t+"/l.jsonl"); b=SimBroker(2000,lim,base,led)
        curve=run(VolTarget(BuyAndHold("QQQ"),0.15),bars,b,led,st,en)
        recs=[json.loads(l) for l in open(t+"/l.jsonl")]
    eq={p.date.isoformat():p.equity for p in curve}
    fills=[r["payload"] for r in recs if r["kind"]=="fill"]
    print(name,sorted({k for f in fills for k in f}))
    yrs=(curve[-1].date-curve[0].date).days/365.25
    mean_eq=sum(eq.values())/len(eq)
    notional=sum(f["qty"]*f["price"] for f in fills)
    # per-fill notional / equity on the previous close, summed
    import bisect
    ds=sorted(eq)
    tsum=0
    for f in fills:
        d=f.get("sim_date") or f.get("date")
        tsum+= f["qty"]*f["price"]/ (mean_eq if not d else eq.get(d,mean_eq))
    print(name,"mean_eq",round(mean_eq),"turn_per_yr_on_mean_eq",round(notional/yrs/mean_eq,2),"fills/yr",round(len(fills)/yrs,1),"avg fill $",round(notional/len(fills)),"min fill $",round(min(f['qty']*f['price'] for f in fills),2), "yrs",round(yrs,2))
