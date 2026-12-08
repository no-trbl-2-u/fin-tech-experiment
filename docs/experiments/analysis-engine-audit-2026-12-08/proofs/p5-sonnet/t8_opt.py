import sys, shutil, os, json, math, io, contextlib
sys.path.insert(0, "scripts")
from common import *
from types import SimpleNamespace as NS
from datetime import datetime, timezone
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
import fetch_option_bars as fo
from engine import options as opt
utc = timezone.utc
print("third Fridays:", [e.isoformat() for e in fo.expiries()])
# synthetic SPY
rnd = random.Random(4); p = 450.0; spy = {}
for d in weekdays(fo.SPY_START, date(2024,12,2)):
    p *= math.exp(0.0003 + 0.008*rnd.gauss(0,1)); spy[d] = round(p,2)
def stock_bars(): return [NS(timestamp=datetime(d.year,d.month,d.day,4 if d.month in (4,5,6,7,8,9,10) else 5,0,tzinfo=utc), open=c, high=c, low=c, close=c, volume=10) for d,c in spy.items()]
class SC:
    def get_stock_bars(s, req): return NS(data={"SPY": stock_bars()})
contracts = fo.pick_contracts(spy)
print("n contracts", len(contracts), contracts[0], contracts[-1])
# option closes = model price at window 20, premium 0, rate 0, x1.10
closes_list = lambda: sorted(spy)
def model(sym, d, mult=1.10):
    c = opt.parse_occ(sym); hist = [spy[x] for x in sorted(spy) if x < d]
    return round(opt.model_price(c, spy[d], d, hist, 0.0, 20)*mult, 4)
class OC:
    def __init__(s, late=False): s.late=late
    def get_option_bars(s, req):
        sym, a, b = req
        out = [NS(timestamp=datetime(d.year,d.month,d.day,4,tzinfo=utc), open=1,high=1,low=1,close=model(sym,d),volume=5) for d in weekdays(a,b) if d in spy]
        if s.late: out.append(NS(timestamp=datetime(2024,12,3,5,tzinfo=utc),open=1,high=1,low=1,close=1,volume=1))
        return NS(data={sym: out})
rb = lambda sym, a, b: (sym, a, b)
try:
    fo.run_fetch(f"{W}/o_late", SC(), OC(late=True), stock_request=lambda *a: None, option_request=rb)
except Exception as e: print("late bar:", type(e).__name__, str(e)[:90], "| dir exists:", os.path.exists(f"{W}/o_late"))
meta = fo.run_fetch(f"{W}/o", SC(), OC(), stock_request=lambda *a: None, option_request=rb)
print("fetched rows", sum(c["rows"] for c in meta["contracts"]), "windows end max", max(c["end"] for c in meta["contracts"]))
res = fo.compare(f"{W}/o", 0.063, 20, None, 0.0, "mult")
print("compare median_gap (expect 0.10):", round(res["median_gap"],6), "calls", round(res["calls_median_gap"],6), "puts", round(res["puts_median_gap"],6), "days", res["days"])
print("by_half keys", list(res["by_half"]), {h: round(v["worst_median"],5) for h,v in res["by_half"].items()})
# close = model priced at vol*(1+0.2): fit should find mult ~0.2 at window 20
class OC2(OC):
    def get_option_bars(s, req):
        sym, a, b = req; c = opt.parse_occ(sym)
        out=[]
        for d in weekdays(a,b):
            if d not in spy: continue
            hist=[spy[x] for x in sorted(spy) if x < d]
            v = opt.realised_vol(hist, 20)*1.2
            t = opt.years_to_expiry(d, c.expiry)
            px = opt.bs_price(c.right, spy[d], c.strike, t, 0.0, v) if t>0 else opt.intrinsic(c.right, spy[d], c.strike)
            out.append(NS(timestamp=datetime(d.year,d.month,d.day,4,tzinfo=utc),open=1,high=1,low=1,close=round(px,6),volume=5))
        return NS(data={sym: out})
fo.run_fetch(f"{W}/o2", SC(), OC2(), stock_request=lambda *a: None, option_request=rb)
f = fo.fit(f"{W}/o2", 0.063, None, windows=(20,), grids={"mult":[i*0.01 for i in range(0,41)]})
print("fit chosen:", f["chosen"], "days", f["days"], f["fit_days"])
