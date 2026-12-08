import os, sys, csv, random, tempfile
from datetime import date, timedelta, datetime, timezone
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import forward_sim as fs
from engine.broker import load_costs
from engine.governor import load_limits
R="/home/user/fin-tech-experiment/config/"
limits=load_limits(R+"limits.yaml"); costs=load_costs(R+"costs.yaml")
random.seed(1)
bd=tempfile.mkdtemp()
def write(name,days,start,px0,drift,vol,overrides={}):
    px=px0; rows=[]
    for d in days:
        o=px; px*=1+random.gauss(drift,vol)
        if d in overrides: px=o*(1+overrides[d])
        rows.append((d.isoformat(),o,max(o,px)*1.001,min(o,px)*0.999,px,1e6))
    with open(os.path.join(bd,name),"w",newline="") as f:
        w=csv.writer(f); w.writerow("date,open,high,low,close,volume".split(",")); w.writerows(rows)
alld=[date(2026,3,1)+timedelta(days=i) for i in range((date(2026,12,12)-date(2026,3,1)).days)]
wk=[d for d in alld if d.weekday()<5 and d>=date(2026,11,2) and d!=date(2026,11,26)]
write("SPY.csv",wk,0,500,0.0005,0.008)
# BTC: uptrend, then Saturday 12-05 crash -10%, Sunday recovers +11.2%
ov={date(2026,12,5):-0.10,date(2026,12,6):0.112}
write("BTC_USD.csv",alld,0,60000,0.002,0.003,ov)
cands=[({"symbol":"SPY","strategy":"buyhold"},True)]
for label,now in (("scheduled 21:23Z Fri 12-11",datetime(2026,12,11,21,23,tzinfo=timezone.utc)),
                  ("after 00:05Z Sat 12-12",datetime(2026,12,12,0,5,tzinfo=timezone.utc))):
    res=fs.simulate(cands,bd,limits,costs,now=now)
    b=[x for x in res["baselines"] if x["id"]=="btc-trend"][0]
    print(label,"| days",res["days"],"| btc-trend:",b["status"],b.get("reason",""),b.get("total_return"),b.get("max_drawdown"))
    if b["status"]=="ran": print("  btc curve (benchmark dates only):",b["curve"])

# weekend drawdown hidden by the cut to the benchmark's dates
from functools import partial
from engine.backtest import run
from engine.data import load_bars_csv
from engine.metrics import compare
bt=load_bars_csv(os.path.join(bd,"BTC_USD.csv"),symbol="BTC/USD",asset_class="crypto")
want=[date(2026,12,3)+timedelta(days=i) for i in range(9) if (date(2026,12,3)+timedelta(days=i)).weekday()<5]
strat=fs.baselines.build("btc-trend")
curve,f,r=fs._run(strat,bt,want[-1],limits,costs,partial(run,asset_class="crypto"))
full=[(p.date,p.equity) for p in curve]
cut=[(d,e) for d,e in full if d in set(want)]
def mdd(c):
    pk=0;m=0
    for _,e in c: pk=max(pk,e); m=max(m,1-e/pk)
    return m
print("max drawdown full calendar:",round(mdd(full),4),"cut to weekdays:",round(mdd(cut),4))
print("Sat 12-05 equity",[round(e,1) for d,e in full if d==date(2026,12,5)],"Fri",[round(e,1) for d,e in full if d==date(2026,12,4)])
