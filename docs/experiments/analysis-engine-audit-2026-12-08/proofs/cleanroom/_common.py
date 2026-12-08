import sys, tempfile, logging, yaml
from pathlib import Path
from datetime import date, datetime, timezone
logging.disable(logging.WARNING)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))
sys.path.insert(0, str(HERE / "frozen"))
import sim as mine                                   # the frozen blind build
from engine.broker import SimBroker, Order, load_costs
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.data import Bar
LIM = str(HERE.parents[4] / "config/limits.yaml"); CST = str(HERE.parents[4] / "config/costs.yaml")
def ebar(d, o, c, sym="QQQ"):
    return Bar(sym, d, o, max(o, c), min(o, c), c, 1e6, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc))
def eng_broker(cash=2000.0):
    led = Ledger(Path(tempfile.mkdtemp()) / "l.jsonl")
    return SimBroker(cash, load_limits(LIM), load_costs(CST), led), led
def my_broker(cash=2000.0):
    return mine.Broker(cash, yaml.safe_load(open(CST)), yaml.safe_load(open(LIM)))
