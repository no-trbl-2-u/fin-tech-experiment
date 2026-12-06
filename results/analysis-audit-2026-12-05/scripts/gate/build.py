import sys, json, tempfile
from datetime import date
from pathlib import Path
R="/home/user/fin-tech-experiment"; sys.path.insert(0,R)
D="/tmp/claude-0/s/334031442525/scratchpad/audit/gate/data/"
from engine.backtest import run, run_multi
from engine.broker import SimBroker, load_costs
from engine.data import SessionClock, load_bars_csv
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.metrics import benchmark_curve, compare
from engine.strategies import BuyAndHold, TrendSMAWeekly, VolTarget, Rotate
END=date(2024,12,2)
costs=load_costs(R+"/config/costs.yaml"); limits=load_limits(R+"/config/limits.yaml")
def mk(kind,sym,out=None):
    s = BuyAndHold(sym) if kind.startswith("bh") else TrendSMAWeekly(sym,26)
    if kind=="bh_vt": s=VolTarget(s,0.15)
    if out: s=Rotate(s,out)
    return s
def go(name,kind,sym,bars,outbars,bench,start,cal):
    tmp=tempfile.mkdtemp(); led=Ledger(Path(tmp)/"l.jsonl")
    br=SimBroker(2000.0,limits,costs,led)
    st=mk(kind,sym,"IEF" if outbars else None)
    if outbars: c=run_multi(st,{sym:bars,"IEF":outbars},br,led,start,END)
    else: c=run(st,bars,br,led,start,END)
    assert c[-1].date<=END
    bc=benchmark_curve(bench,[p.date for p in c],2000.0)
    cm=compare(c,bc)
    return {"name":name,"dates":[p.date.isoformat() for p in c],"s":[p.equity for p in c],"b":[v for _,v in bc],
            "cmp":{k:cm[k] for k in("strategy","benchmark")},"trades":br.n_fills}
out=[]
# window A: 2016-2024
clk=None
spy=load_bars_csv(D+"spy_daily.csv","SPY"); qqq=load_bars_csv(D+"qqq_daily.csv","QQQ"); ief=load_bars_csv(D+"ief_daily.csv","IEF")
A=date(2016,1,4)
for n,k,o in [("A:QQQ bh+vt15 (paper rule)","bh_vt",0),("A:QQQ trendw26 (0010)","tw",0),("A:QQQ trendw26>IEF (0011)","tw",1),("A:QQQ buyhold","bh",0)]:
    out.append(go(n,k,"QQQ",qqq,ief if o else None,spy,A,True))
# window B long
c=lambda s: SessionClock(use_calendar=False,asset_class="us_equity")
nq=load_bars_csv(D+"nasdaq100_daily.csv","QQQ",clock=c(0)); um=load_bars_csv(D+"us_market_daily.csv","SPY",clock=c(0))
B=date(1986,1,2)
for n,k in [("B:NDX bh+vt15","bh_vt"),("B:NDX trendw26","tw"),("B:NDX buyhold","bh")]:
    out.append(go(n,k,"QQQ",nq,None,um,B,False))
json.dump(out,open("curves.json","w"))
for o in out:
    s,b=o["cmp"]["strategy"],o["cmp"]["benchmark"]
    print(o["name"],o["dates"][0],o["dates"][-1],"ret %.3f vs %.3f dd %.3f vs %.3f ratio %.3f trades %d"%(s["total_return"],b["total_return"],s["max_drawdown"],b["max_drawdown"],s["max_drawdown"]/b["max_drawdown"],o["trades"]))
