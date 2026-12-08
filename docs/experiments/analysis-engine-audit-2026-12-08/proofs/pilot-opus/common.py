import sys, os, tempfile
sys.path.insert(0, "/home/user/fin-tech-experiment/tests")
sys.path.insert(0, "/home/user/fin-tech-experiment")
from datetime import date, timedelta
from engine.broker import SimBroker
from engine.ledger import Ledger
from engine.data import SessionClock, build_bar
from helpers import relaxed_limits, costs
CLOCK = SessionClock(use_calendar=False)
CCLOCK = SessionClock(use_calendar=False, asset_class="crypto")
def bars(sym, dates, closes, opens=None, clock=CLOCK):
    opens = opens or closes
    return tuple(build_bar(sym, d, o, max(o,c)*1.01, min(o,c)*0.99, c, 1000, clock) for d,o,c in zip(dates, opens, closes))
def wdays(start, n):
    d, out = start, []
    while len(out) < n:
        if d.weekday() < 5: out.append(d)
        d += timedelta(days=1)
    return out
def broker(cash=10_000, fractional=True, **c):
    led = Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl"))
    return SimBroker(cash, relaxed_limits(), costs(**c), led, fractional=fractional), led
def recs(led, kind):
    return [r["payload"] for r in led if r["kind"] == kind]
