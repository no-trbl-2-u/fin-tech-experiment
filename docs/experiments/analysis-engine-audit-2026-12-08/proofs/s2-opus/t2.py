import os, tempfile
from datetime import date, datetime, timezone
from engine.broker import SimBroker, Order, Fill, Rejection
from engine.data import Bar
from engine.governor import check
from tests.helpers import relaxed_limits, costs
class L(list):
    def append(self, kind, payload): super().append({"kind": kind, "payload": payload})
def bar(sym, d, o, c=None):
    c = o if c is None else c
    return Bar(sym, d, o, max(o, c), min(o, c), c, 1000.0, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc))
D1, D2, D3 = date(2020,1,2), date(2020,1,3), date(2020,1,6)

# clipped buy under $1
led = L(); b = SimBroker(100.5, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 100.0))
b.submit(Order("X", "buy", 1.0, 100.0, signal_date=D1)); b.mark_close(bar("X", D2, 99.0, 99.0))
b.begin_session(bar("X", D3, 100.0))
f = b.submit(Order("X", "buy", 0.0102, 99.0, signal_date=D2))
print("clip:", type(f).__name__, getattr(f, "qty", None), getattr(f, "reasons", None),
      "fill notional", (f.qty*f.price if isinstance(f, Fill) else None), "(expected: refused, under $1 minimum)")
print("   notes", [x["payload"] for x in led if x["kind"]=="note"])

# min-notional checked at est_price, not fill price
led = L(); b = SimBroker(1000, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 1.0)); b.mark_close(bar("X", D1, 1.0)); b.begin_session(bar("X", D2, 0.5))
f = b.submit(Order("X", "buy", 1.0, 1.0, signal_date=D1))
print("minnotional at fill price $0.5:", type(f).__name__, "notional", getattr(f,"qty",0)*getattr(f,"price",0), "(doc: refused under $1 at the fill price)")

# governor daily loss stop pct base
lim = relaxed_limits(); lim.pop("daily_loss_stop_usd"); lim["daily_loss_stop_pct"] = 3
st = {"equity": 9705.0, "cash": 9705.0, "positions": {}, "cumulative_loss_usd": 295.0, "today_loss_usd": 295.0, "orders_today": 0}
d = check({"symbol":"X","asset_class":"us_equity","side":"buy","qty":1,"est_price":10.0,"order_type":"market"}, st, lim)
print("daily stop: loss 2.95% of day-start equity 10000 ->", d.allowed, d.reasons, "(3% stop of day-start would allow)")

# governor: sell more than held with allow_short false; sell equal held w/ caps
st = {"equity": 100.0, "cash": 0.0, "positions": {"X": 10.0}, "cumulative_loss_usd": 1e8, "today_loss_usd": 1e8, "orders_today": 0}
lim2 = relaxed_limits(permanent_stop_usd=1, max_order_usd=1)
d = check({"symbol":"X","asset_class":"us_equity","side":"sell","qty":10,"est_price":10.0,"order_type":"market"}, st, lim2)
print("reducing sell after stops:", d.allowed, d.reasons, "(expected True)")
d = check({"symbol":"x","asset_class":"us_equity","side":"sell","qty":10,"est_price":10.0,"order_type":"market"}, st, lim2)
print("reducing sell lowercase symbol:", d.allowed, d.reasons)
# position cap: index ETF exempt us_equity only
lim3 = relaxed_limits(max_position_pct=25)
st = {"equity": 1000.0, "cash": 1000.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0, "orders_today": 0}
for sym, ac, q in (("SPY","us_equity",9.9),("SPY","crypto",9.9),("AAPL","us_equity",2.6),("AAPL","us_equity",2.5)):
    d = check({"symbol":sym,"asset_class":ac,"side":"buy","qty":q,"est_price":100.0,"order_type":"market"}, st, lim3)
    print("poscap", sym, ac, q, d.allowed, d.reasons)
# blocked
for s in ("ANT","ant"," A N T","ANT.U","ANT/USD","ANTX","ANT   261218C00100000"):
    d = check({"symbol":s,"asset_class":"us_equity","side":"buy","qty":1,"est_price":10.0,"order_type":"market"}, st, relaxed_limits())
    print("block", repr(s), not d.allowed and any("blocked" in r for r in d.reasons))
# NaN est / qty
for q, p in ((float('nan'),10.0),(1,float('nan')),(0,10.0),(-1,10.0)):
    d = check({"symbol":"X","asset_class":"us_equity","side":"buy","qty":q,"est_price":p,"order_type":"market"}, st, relaxed_limits())
    print("bad input", q, p, d.allowed)
