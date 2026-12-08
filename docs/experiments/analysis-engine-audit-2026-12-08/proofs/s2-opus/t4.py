from datetime import date, datetime, timezone
from engine.broker import SimBroker, Order, scale_costs, stress_mark
from engine.data import Bar
from tests.helpers import relaxed_limits, costs
class L(list):
    def append(self, kind, payload): super().append({"kind": kind, "payload": payload})
def bar(sym, d, o):
    return Bar(sym, d, o, o, o, o, 1.0, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc))
D1, D2 = date(2020,1,2), date(2020,1,3)
c = costs(crypto={"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5})
b = SimBroker(10000, relaxed_limits(), c, L())
b.begin_session(bar("BTC/USD", D1, 100.0)); b.mark_close(bar("BTC/USD", D1, 100.0)); b.begin_session(bar("BTC/USD", D2, 100.0))
f = b.submit(Order("BTC/USD", "buy", 2.0, 100.0, asset_class="crypto", signal_date=D1))
print("crypto buy price", f.price, "exp 100.1; fee", f.fee, "exp", 2*100.1*0.0025, "cash", b.cash(), "exp", 10000-2*100.1*1.0025)
f = b.submit(Order("BTC/USD", "sell", 2.0, 100.0, asset_class="crypto", signal_date=D1))
print("crypto sell price", f.price, "exp 99.9; fee", f.fee, "exp", 2*99.9*0.0025, "pnl", f.realised_pnl, "exp", 2*99.9*0.9975-2*100.1*1.0025)
print("sizing_buffer crypto", b.sizing_buffer("crypto"), "exp 0.0035; equity", b.sizing_buffer())
b2 = SimBroker(100, relaxed_limits(), c, L())
b2.begin_session(bar("BTC/USD", D1, 100.0)); b2.mark_close(bar("BTC/USD", D1, 100.0)); b2.begin_session(bar("BTC/USD", D2, 100.0))
r = b2.submit(Order("BTC/USD", "buy", 0.999, 100.0, asset_class="crypto", signal_date=D1)); print("crypto over cash", type(r).__name__, r.reasons, "cash", b2.cash())
b3 = SimBroker(100, relaxed_limits(), costs(), L())
b3.begin_session(bar("BTC/USD", D2, 100.0))
r = b3.submit(Order("BTC/USD", "buy", 0.5, 100.0, asset_class="crypto", signal_date=D1)); print("crypto no section", type(r).__name__, r.reasons)
sc = scale_costs(c | {"commission_usd": 1.0, "half_spread_bps": 0.5}, 2); print("scaled", sc)
print(stress_mark(0.1, 0.05, 0.04, -0.2, 0.05))
