import sys, json, tempfile, os
sys.dont_write_bytecode=True
R="/home/user/fin-tech-experiment"; sys.path.insert(0,R)
from datetime import date
from engine.backtest import run
from engine.broker import SimBroker, load_costs, scale_costs
from engine.data import SessionClock, load_bars_csv
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.metrics import benchmark_curve, compare
from engine.strategies import BuyAndHold, VolTarget
D="/tmp/claude-0/s/334031442525/scratchpad/audit/fills/data"
base=load_costs(R+"/config/costs.yaml"); lim=load_limits(R+"/config/limits.yaml")
def case(name, sym_csv, bench_csv, start, end, cal):
    clk=(lambda: None) if cal else (lambda: SessionClock(use_calendar=False, asset_class="us_equity"))
    bars=load_bars_csv(sym_csv,symbol="QQQ",clock=clk())
    bb=load_bars_csv(bench_csv,symbol="SPY",clock=clk())
    assert bars[-1].date<=date(2024,12,2) or not cal
    out=[]
    for m in [0,0.5,1,2,3,4,6,8,12,20]:
        costs=scale_costs(base,m)
        with tempfile.TemporaryDirectory() as t:
            led=Ledger(t+"/l.jsonl"); b=SimBroker(2000,lim,costs,led)
            curve=run(VolTarget(BuyAndHold("QQQ"),0.15),bars,b,led,start,end)
            assert curve[-1].date<=end
            dates=[p.date for p in curve]; bc=benchmark_curve(bb,dates,2000); c=compare(curve,bc)
            s,bm=c["strategy"],c["benchmark"]
            recs=[json.loads(l) for l in open(t+"/l.jsonl")]
        fills=[r for r in recs if r["kind"]=="fill"]
        notes=[r for r in recs if r["kind"]=="note"]
        notional=sum(r["payload"]["qty"]*r["payload"]["price"] for r in fills)
        yrs=(dates[-1]-dates[0]).days/365.25
        skip=sum(1 for n in notes if "under" in json.dumps(n["payload"]).lower() or "min" in json.dumps(n["payload"]).lower())
        clip=sum(1 for n in notes if "clipped_buy" in n["payload"])
        out.append(dict(case=name,mult=m,fills=len(fills),yrs=round(yrs,2),notional=round(notional),turn_per_yr=round(notional/yrs/2000,3),
          ret=round(s["total_return"],4),bench=round(bm["total_return"],4),dd_ratio=round(s["max_drawdown"]/bm["max_drawdown"],4),
          gate=(s["total_return"]>=bm["total_return"] and s["max_drawdown"]<=0.75*bm["max_drawdown"]),cagr=round(s["cagr"],5),bcagr=round(bm["cagr"],5),
          end_eq=round(s["end_equity"],2),skip_notes=skip,clip_notes=clip,notekinds=sorted({k for n in notes for k in n["payload"]})[:6]))
    return out
res=case("QQQ_2016_2024",D+"/qqq.csv",D+"/spy.csv",date(2016,1,4),date(2024,12,2),True)
res+=case("NDX_1986_2015",D+"/ndx_long.csv",D+"/mkt_long.csv",date(1986,1,2),date(2015,12,31),False)
json.dump(res,open("drag.json","w"),indent=1)
for r in res: print(r)
