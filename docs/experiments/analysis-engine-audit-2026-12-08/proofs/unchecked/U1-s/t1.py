import tempfile, pathlib
from datetime import date, datetime, timedelta, timezone
from engine.data import Bar
from engine.backtest import run_multi
from engine.broker import SimBroker, load_costs
from engine.governor import load_limits
from engine.ledger import Ledger
R="/home/user/fin-tech-experiment/config/"
limits=load_limits(R+"limits.yaml"); costs=load_costs(R+"costs.yaml")
def days(n):
    d=date(2020,1,6); out=[]
    while len(out)<n:
        if d.weekday()<5: out.append(d)
        d+=timedelta(1)
    return out
D=days(8)
def mk(sym,opens,closes):
    return [Bar(sym,d,float(o),float(max(o,c)),float(min(o,c)),float(c),1e6,datetime(d.year,d.month,d.day,21,tzinfo=timezone.utc)) for d,o,c in zip(D,opens,closes)]
A=mk("SPY",[100,100,100,100,98,98,98,98],[100,100,100,100,98,98,98,98])  # A gaps down day5
B=mk("QQQ",[50]*8,[50]*8)
class Sw:
    def target_weights(self,bars,ctx):
        n=len({b.date for b in bars if b.symbol=="SPY"})
        return {"SPY":1.0,"QQQ":0.0} if n<4 else {"SPY":0.0,"QQQ":1.0}
def go(fractional, cost=costs, sw=Sw):
    tmp=pathlib.Path(tempfile.mkdtemp())
    led=Ledger(tmp/"l.jsonl")
    br=SimBroker(10000,limits,cost,led)
    curve=run_multi(sw(),{"SPY":A,"QQQ":B},br,led,D[0],D[-1],fractional=fractional)
    return br,led,curve
for fr in (True,False):
    br,led,curve=go(fr)
    print("fractional",fr,"cash",br.cash(),"pos",br.positions(),"eq",br.equity())
    for r in led:
        if r["kind"] in("fill","refusal","note"): print("  ",r["kind"],{k:v for k,v in r["payload"].items() if k in("symbol","side","qty","price","reasons","msg","sized_qty","date")})
