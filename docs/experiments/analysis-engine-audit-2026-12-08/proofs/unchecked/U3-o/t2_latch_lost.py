"""The paper-run workflow carries only ledger.jsonl between runs (paper-ledger branch); the latch file beside it is not carried."""
import tempfile, os, shutil
from engine.ledger import Ledger
from engine.safety import Safety, HALT
base = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
limits = {"permanent_stop_usd": 2000}
# run 1 (runner A): peak 100, then 25% down -> halt trips
a = os.path.join(base, "runA"); os.makedirs(a)
led = Ledger(os.path.join(a, "ledger.jsonl")); s = Safety(led, limits)
s.observe(100.0, 0.0); r1 = s.observe(75.0, 0.0)
print("run1:", r1, "files:", sorted(os.listdir(a)))
# workflow: persist-ledger copies ledger.jsonl only; next run does `git show origin/paper-ledger:ledger.jsonl > results/paper/ledger.jsonl`
b = os.path.join(base, "runB"); os.makedirs(b)
shutil.copy(os.path.join(a, "ledger.jsonl"), os.path.join(b, "ledger.jsonl"))
led2 = Ledger(os.path.join(b, "ledger.jsonl")); s2 = Safety(led2, limits)
r2 = s2.observe(80.0, 0.0)   # partly recovered: 20% below peak, under the 22% second line
print("run2 (fresh runner, same ledger):", r2)
from engine.governor import check
import inspect; print("governor.check signature:", inspect.signature(check))
from engine.governor import load_limits
from engine.broker import Order
lim = load_limits("/home/user/fin-tech-experiment/config/limits.yaml")
o = Order("SPY", "buy", 0.05, est_price=100.0)
st1 = {"equity": 75.0, "cash": 75.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0, "orders_today": 0, **r1}
st2 = {"equity": 80.0, "cash": 80.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0, "orders_today": 0, **r2}
print("governor run1 buy:", check(o.to_governor(), st1, lim))
print("governor run2 buy:", check(o.to_governor(), st2, lim))
