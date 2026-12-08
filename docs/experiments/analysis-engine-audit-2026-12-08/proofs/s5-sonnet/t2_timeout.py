import tempfile, datetime
from common import *
from engine.broker import Order
tmp = tempfile.mkdtemp()
c = Fake(); c.raise_after = True      # server accepted the order, client timed out
led, b = mk(tmp, c, request_builder=builder)
o = Order("SPY", "buy", 2.5, 700.0, signal_date=datetime.date(2026,12,7))
r = b.submit(o)
print("submit ->", r)
print("order exists at broker:", len(c.orders))
print("tracked open orders (expect 1, so refresh follows it):", len(b._open_orders()))
# broker later fills it
for co, ord_ in c.orders.items():
    ord_.status="filled"; ord_.filled_qty="2.5"; ord_.filled_avg_price="700"
fu = b.refresh_pending(60)
print("refresh updated:", fu.updated, "fills in ledger:", sum(1 for r in led if r["kind"]=="fill"))
