import tempfile, datetime
from common import *
from engine.broker import Order
tmp = tempfile.mkdtemp()
c = Fake()
orig = c.submit_order
def sub(order_data):
    o = orig(order_data); o.status = "rejected"; return o
c.submit_order = sub
led, b = mk(tmp, c, request_builder=builder)
print(b.submit(Order("SPY","buy",2.0,700.0,signal_date=datetime.date(2026,12,7))))
