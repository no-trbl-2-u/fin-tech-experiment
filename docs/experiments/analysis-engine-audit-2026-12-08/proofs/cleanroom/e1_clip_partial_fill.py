"""E1: a buy the cash cannot pay at the open. Spec (sim-broker.md:8, :54): broker-side rejection ("no cash"),
partial fills not covered. Engine (broker.py:460-470): fills what the cash buys."""
from _common import *
d0, d1 = date(2019, 10, 31), date(2019, 11, 1)
eb, led = eng_broker(); eb.begin_session(ebar(d0, 100, 100)); eb.mark_close(ebar(d0, 100, 100))
qty = 2000 / (100 * (1 + 0.005 + 0.00015))          # weights_to_orders sizing at the close, buffer 0.515%
qty = int(qty * 1e6) / 1e6
eb.begin_session(ebar(d1, 101, 101))                  # +1% gap up at the open
r = eb.submit(Order("QQQ", "buy", qty, est_price=100, signal_date=d0))
print("engine :", type(r).__name__, getattr(r, "qty", None), "cash", round(eb.cash(), 6))
mb = my_broker(); mb.begin_session(d0, {"QQQ": 100}); mb.mark({"QQQ": 100}); mb.begin_session(d1, {"QQQ": 101})
f = mb.submit(dict(symbol="QQQ", side="buy", qty=qty, est_price=100 * 1.00515, asset_class="us_equity",
                   order_type="market", signal_date=d0))
print("spec   :", "Fill" if f else "Rejection", mb.refusals[-1][2] if not f else f["qty"], "cash", mb.cash)
