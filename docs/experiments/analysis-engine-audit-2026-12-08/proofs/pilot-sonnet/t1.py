import sys; sys.path[:0]=['tests','.']
from datetime import date, timedelta
from engine.data import SessionClock, build_bar
from engine.backtest import run, run_multi
from engine.broker import SimBroker
from engine.strategies import *
from engine.ledger import Ledger
import helpers, inspect
print(inspect.signature(Ledger.__init__))
clock=SessionClock(use_calendar=False)
def mk(sym, start, closes, opens=None):
    out=[];d=start;i=0
    while i<len(closes):
        if d.weekday()<5:
            c=closes[i]; o=opens[i] if opens else c
            out.append(build_bar(sym,d,o,max(o,c)*1.01,min(o,c)*0.99,c,1000,clock)); i+=1
        d+=timedelta(days=1)
    return tuple(out)
import tempfile,os
def mkb(cash=10000,**c):
    led=Ledger(os.path.join(tempfile.mkdtemp(),'l.jsonl')) 
    return SimBroker(cash, helpers.relaxed_limits(), helpers.costs(**c), led), led
# A: buy&hold fill timing
bars=mk('SPY',date(2020,1,6),[100,110,120,130],opens=[100,105,115,125])
b,led=mkb()
cur=run(BuyAndHold('SPY'),bars,b,led,bars[0].date,bars[-1].date)
print([ (p.date,round(p.equity,2)) for p in cur]); print(b.positions(), b.cash())
# costs
b,led=mkb(half_spread_bps=10,slippage_bps=10,commission_usd=1)
cur=run(BuyAndHold('SPY'),bars,b,led,bars[0].date,bars[-1].date)
print(b.positions(), b.cash(), [round(p.equity,2) for p in cur])
