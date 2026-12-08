import tempfile, datetime, sys
sys.path.insert(0,"scripts")
from common import *
from engine.broker import Order, Pending
from engine.strategies import weights_to_orders
from daily_paper_run import orders_logged_today
tmp = tempfile.mkdtemp()
c = Fake(); led, b = mk(tmp, c, request_builder=builder)
d = datetime.date(2026,12,7)
o1 = weights_to_orders({"SPY":1.0}, b.positions(), 2000.0, {"SPY":700.0}, d)
print("run1 orders", [(o.side,o.qty) for o in o1]); print(b.submit(o1[0]))
# next UTC day (e.g. manual dispatch 00:30 UTC), order still pending at Alpaca (DAY order queued for open)
now2 = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
print("guard orders_logged_today on next UTC day:", orders_logged_today(led, now2))
b.refresh_pending(60)
o2 = weights_to_orders({"SPY":1.0}, b.positions(), 2000.0, {"SPY":700.0}, d)
print("run2 orders", [(o.side,o.qty) for o in o2], "-> would be sent again; broker submits:", len(c.submits))
