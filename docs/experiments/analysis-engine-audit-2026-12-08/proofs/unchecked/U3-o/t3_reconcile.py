import tempfile, os
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash
d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
led = Ledger(os.path.join(d, "l.jsonl"))
record_starting_cash(led, 2000)
led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 500.0, "fee": 0.0})
# right answer: ledger cash 1500, SPY 1
print("match:", reconcile(led, {"SPY": 1.0}, 1500.0, 0.01, record=False).ok)
print("cash off by 400:", reconcile(led, {"SPY": 1.0}, 1100.0, 0.01, record=False).differences)
print("broker cash NaN:", reconcile(led, {"SPY": 1.0}, float("nan"), 0.01, record=False))
print("broker qty NaN:", reconcile(led, {"SPY": float("nan")}, 1500.0, 0.01, record=False))
try:
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": float("nan"), "fee": 0.0}); print("ledger took NaN price")
    print("ledger NaN fill:", reconcile(led, {"SPY": 2.0}, 0.0, 0.01, record=False))
except Exception as e:
    print("ledger refused NaN:", type(e).__name__, e)
