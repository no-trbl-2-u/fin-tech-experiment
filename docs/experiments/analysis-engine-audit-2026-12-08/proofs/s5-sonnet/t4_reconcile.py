import tempfile
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash
tmp = tempfile.mkdtemp(); l = Ledger(tmp + "/l.jsonl")
record_starting_cash(l, 2000, broker="alpaca_paper")
l.append("fill", {"symbol":"SPY","side":"buy","qty":2.0,"price":700.0,"broker":"alpaca_paper"})
# paper account: cash 100000-1400, 2 SPY
r = reconcile(l, {"SPY": 2.0}, 100000-1400, 0.5, broker="alpaca_paper")
print(r.ok, r.differences)
# starting_cash note missing broker field, filter by broker
l2 = Ledger(tmp + "/m.jsonl"); record_starting_cash(l2, 2000)
r = reconcile(l2, {}, 2000, 0.5, broker="alpaca_paper", record=False)
print("no-broker starting note with broker filter:", r.ok, r.differences)
