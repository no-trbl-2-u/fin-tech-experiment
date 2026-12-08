import tempfile, random
from datetime import date, timedelta
from pathlib import Path
from engine.data import SessionClock, build_bar
from engine.strategies import RegimeFilter
from engine import regime
from engine.backtest import run
from engine.broker import SimBroker
from engine.ledger import Ledger
random.seed(3)
clock=SessionClock(use_calendar=False)
d=date(2026,1,5); bars=[]; px=100.0; vals=[]
while len(bars)<120:
    if d.weekday()<5:
        px*=1+random.gauss(0.0005,0.012)
        bars.append(build_bar("QQQ",d,px,px*1.002,px*0.998,px,1e6,clock)); vals.append(px)
    d+=timedelta(days=1)
rf=RegimeFilter("QQQ",["up-calm","up-volatile"])
full=regime.tags([[b.date,b.close] for b in bars])
bad=0
for i in range(len(bars)):
    if rf.tag(bars[:i+1])!=full[i][1]: bad+=1
print("tag mismatches vs engine.regime.tags:",bad)
limits=dict(permanent_stop_usd=1500,mode="paper",armed=False,allow_short=False,allowed_asset_classes=["us_equity"],
 blocked_symbols=[],max_position_pct=100,max_orders_per_day=10,daily_loss_stop_pct=50,max_order_pct=100,index_etf_symbols=["QQQ"])
costs=dict(half_spread_bps=0.5,slippage_bps=1.0,commission_usd=0.0,short_term_tax_rate=0.24)
with tempfile.TemporaryDirectory() as t:
    led=Ledger(Path(t)/"l.jsonl"); br=SimBroker(2000,limits,costs,led)
    curve=run(rf,bars,br,led,bars[0].date,bars[-1].date)
    fills=[r["payload"] for r in led if r["kind"]=="fill"]
    ref=[r["payload"] for r in led if r["kind"]=="refusal"]
    print("fills",len(fills),"refusals",len(ref), [r["reasons"] for r in ref][:2])
    # expected: weight at close i = tag(i) in set; position held through day i+1 open fill
    held=0; wrongdays=0
    pos=0.0; idx={b.date:i for i,b in enumerate(bars)}
    fd={}
    for f in fills: fd.setdefault(f["date"],[]).append(f)
    for i,b in enumerate(bars):
        for f in fd.get(b.date.isoformat(),[]): pos+= f["qty"] if f["side"]=="buy" else -f["qty"]
        if i>0:
            want= 1 if full[i-1][1] in ("up-calm","up-volatile") else 0
            have= 1 if pos>1e-9 else 0
            if want!=have: wrongdays+=1
    print("days where held position != previous-close tag signal:",wrongdays)
