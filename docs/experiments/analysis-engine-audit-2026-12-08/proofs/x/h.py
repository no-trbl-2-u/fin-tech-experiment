from datetime import date, timedelta
from engine.data import SessionClock, build_bar
from engine.broker import SimBroker
from engine.ledger import Ledger
import tempfile, os
CLK = SessionClock(use_calendar=False)
def bdays(start, n):
    d, out = start, []
    while len(out) < n:
        if d.weekday() < 5: out.append(d)
        d += timedelta(days=1)
    return out
def mk(sym, dates, closes, opens=None):
    opens = opens or closes
    return tuple(build_bar(sym, d, o, max(o,c), min(o,c), c, 1000, CLK) for d,o,c in zip(dates, opens, closes))
LIM = None
def limits():
    from engine.governor import load_limits
    return None
COSTS0 = {"half_spread_bps":0,"slippage_bps":0,"commission_usd":0,"short_term_tax_rate":0.3}
def ledger():
    return Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl"))
REPO = "."   # the repo root: run from there, as run_all.sh does
def LIMS():
    from engine.governor import load_limits
    return load_limits(REPO+"/config/limits.yaml")
def broker(cash=10000, costs=None, **kw):
    L=ledger()
    return SimBroker(cash, LIMS(), costs or COSTS0, L, **kw), L
