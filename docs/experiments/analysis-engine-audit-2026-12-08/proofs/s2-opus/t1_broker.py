import math
from datetime import date, datetime, timezone
from engine.broker import SimBroker, Order, Fill, Rejection
from engine.data import Bar
from tests.helpers import relaxed_limits, costs

class L(list):
    def append(self, kind, payload): super().append({"kind": kind, "payload": payload})
def bar(sym, d, o, c=None):
    c = o if c is None else c
    return Bar(sym, d, o, max(o, c), min(o, c), c, 1000.0, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc))
D1, D2, D3 = date(2020,1,2), date(2020,1,3), date(2020,1,6)
def show(n, exp, got): print(f"[{ 'OK ' if exp==got or (isinstance(exp,float) and isinstance(got,float) and abs(exp-got)<1e-9) else 'BAD'}] {n}: expected {exp} got {got}")

# a) fill price buy/sell with spread+slip, commission
led = L(); b = SimBroker(10000, relaxed_limits(), costs(half_spread_bps=0.5, slippage_bps=1.0, commission_usd=1.0), led)
b.begin_session(bar("SPY", D1, 100.0)); b.mark_close(bar("SPY", D1, 100.0))
b.begin_session(bar("SPY", D2, 100.0))
f = b.submit(Order("SPY", "buy", 10, 100.0, signal_date=D1))
show("buy price", 100.015, f.price); show("cash after buy", 10000-10*100.015-1, b.cash())
b.mark_close(bar("SPY", D2, 100.0, 110.0)); b.begin_session(bar("SPY", D3, 110.0))
f = b.submit(Order("SPY", "sell", 10, 110.0, signal_date=D2))
show("sell price", 110*(1-1.5e-4), f.price)
exp_pnl = (10*110*(1-1.5e-4) - 1) - (10*100.015 + 1)
show("realised pnl", exp_pnl, f.realised_pnl); show("cash end", 10000 + exp_pnl, b.cash())
show("n_fills", 2, b.n_fills)

# b) broker refusal after governor pass consumes orders_today
led = L(); b = SimBroker(10000, relaxed_limits(max_orders_per_day=1), costs(), led)
b.begin_session(bar("SPY", D1, 100.0)); b.mark_close(bar("SPY", D1, 100.0)); b.begin_session(bar("SPY", D2, 100.0))
r1 = b.submit(Order("SPY", "buy", 1, 100.0, signal_date=D2))  # same-bar signal: broker refusal
r2 = b.submit(Order("SPY", "buy", 1, 100.0, signal_date=D1))  # valid
print("b) r1", type(r1).__name__, r1.reasons)
show("b) valid order after a broker refusal fills (max_orders_per_day=1)", "Fill", type(r2).__name__)
if isinstance(r2, Rejection): print("   r2 reasons", r2.reasons)
print("   ledger kinds", [x["kind"] for x in led])

# c) clipped buy below $1 minimum
led = L(); b = SimBroker(100.5, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 100.0))
f1 = b.submit(Order("X", "buy", 1.0, 100.0, signal_date=D1))
print("c) first", type(f1).__name__, b.cash())
b.mark_close(bar("X", D2, 100.0, 100.0)); b.begin_session(bar("X", D3, 200.0))
f2 = b.submit(Order("X", "buy", 0.005, 100.0, signal_date=D2))   # $0.50 at est; normalise: 0.005*100=0.5 <1 -> refused
print("c) est-notional 0.5 order ->", type(f2).__name__, getattr(f2,'reasons',None))
led = L(); b = SimBroker(0.5+1e-9+0.0, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 100.0))
f3 = b.submit(Order("X", "buy", 0.01, 100.0, signal_date=D1))  # est notional $1 passes; cash 0.5 -> clipped to 0.005 ($0.50)
show("c) clipped fill under $1 refused", "Rejection", type(f3).__name__)
if isinstance(f3, Fill): print("   filled qty", f3.qty, "notional", f3.qty*f3.price)

# d) NaN open
led = L(); b = SimBroker(1000, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, float('nan')))
f4 = b.submit(Order("X", "buy", 1, 100.0, signal_date=D1))
show("d) NaN open: refused", "Rejection", type(f4).__name__); print("   cash", b.cash())
# d2) zero open
led = L(); b = SimBroker(1000, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 0.0))
f5 = b.submit(Order("X", "buy", 1, 100.0, signal_date=D1))
show("d2) zero open: refused", "Rejection", type(f5).__name__); print("   cash", b.cash(), getattr(f5,'price',None))

# e) interest
led = L(); b = SimBroker(1000, relaxed_limits(), costs(short_term_tax_rate=0.5), led, cash_rate={D1:0.001, D2:0.001, D3:0.002})
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 100.0))
show("e) interest day2", 1001.0, b.cash())
b.begin_session(bar("Y", D2, 50.0)); show("e) second symbol same day no extra credit", 1001.0, b.cash())
b.begin_session(bar("X", D3, 100.0)); show("e) day3", 1001*1.002, b.cash())
t = b.tax_report(); show("e) tax", 0.5*b.interest, t["estimated_tax"])

# f) whole shares
led = L(); b = SimBroker(1000, relaxed_limits(), costs(), led, fractional=False)
b.begin_session(bar("X", D1, 100.0)); b.mark_close(bar("X", D1, 100.0)); b.begin_session(bar("X", D2, 100.0))
print("f) whole 1.5 ->", type(b.submit(Order("X", "buy", 1.5, 100.0, signal_date=D1))).__name__)
f6 = b.submit(Order("X", "buy", 3, 100.0, signal_date=D1)); show("f) whole 3", 3, f6.qty)
# sell more than held
r = b.submit(Order("X", "sell", 4, 100.0, signal_date=D1)); print("f) oversell ->", type(r).__name__, r.reasons)
# fractional dust
led = L(); b = SimBroker(1000, relaxed_limits(), costs(), led)
b.begin_session(bar("X", D1, 30.0)); b.mark_close(bar("X", D1, 30.0)); b.begin_session(bar("X", D2, 30.0))
for q in (0.1, 0.2, 0.3):
    b.submit(Order("X", "buy", q, 30.0, signal_date=D1))
held = b.positions()["X"]; print("g) held", repr(held))
r = b.submit(Order("X", "sell", held, 30.0, signal_date=D1)); print("g) sell all ->", type(r).__name__, b.positions())
