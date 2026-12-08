import tempfile, datetime
from common import *
from engine.broker import Order
tmp = tempfile.mkdtemp()
c = Fake(); led, b = mk(tmp, c, request_builder=builder)
o = Order("SPY","buy",3.0,700.0,signal_date=datetime.date(2026,12,7))
b.submit(o); coid = list(c.orders)[0]; od = c.orders[coid]
od.status="partially_filled"; od.filled_qty="1"; od.filled_avg_price="700"; b.refresh_pending(60)
od.status="filled"; od.filled_qty="3"; od.filled_avg_price="701"; b.refresh_pending(60); b.refresh_pending(60)
fills=[r["payload"] for r in led if r["kind"]=="fill"]
print([(f["qty"], round(f["price"],6)) for f in fills], "expect [(1,700),(2,701.5)]")
# status done_for_day / expired handling
o2 = Order("SPY","buy",1.0,700.0,signal_date=datetime.date(2026,12,7)); b.submit(o2)
co2 = list(c.orders)[1]; c.orders[co2].status="done_for_day"
fu=b.refresh_pending(60); print("done_for_day still_open:", len(fu.still_open))
# notional / request fields
from engine.alpaca_adapter import request_fields
print(request_fields(Order("SPY","buy",2.5,700.1),"x"))
print(request_fields(Order("SPY","sell",2.123456789,700.1),"x"))
print(request_fields(Order("SPY","buy",0.29,100.0),"x"))
