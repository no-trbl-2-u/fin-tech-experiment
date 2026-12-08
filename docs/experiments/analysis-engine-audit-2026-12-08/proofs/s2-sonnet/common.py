import tempfile, os
from datetime import date, datetime, timezone
from engine.broker import SimBroker, Order
from engine.data import Bar
from engine.ledger import Ledger
LIM = {"permanent_stop_usd": 5000, "mode": "paper", "armed": False, "allow_short": False,
       "allowed_asset_classes": ["us_equity", "crypto"], "blocked_symbols": [], "max_position_pct": 100,
       "max_order_pct": 100, "max_orders_per_day": 10, "daily_loss_stop_pct": 50}
COST = {"half_spread_bps": 5, "slippage_bps": 5, "commission_usd": 1.0, "short_term_tax_rate": 0.3,
        "crypto": {"fee_taker_bps": 40, "fee_maker_bps": 10, "half_spread_bps": 5, "slippage_bps": 5}}
def bar(sym, d, o, c=None, h=None, l=None):
    c = o if c is None else c
    return Bar(sym, d, o, h or max(o,c), l or min(o,c), c, 1000.0, datetime(d.year,d.month,d.day,tzinfo=timezone.utc))
def mk(cash=1000.0, lim=None, cost=None, **kw):
    p = tempfile.mkdtemp()
    led = Ledger(os.path.join(p, "l.jsonl"))
    return SimBroker(cash, lim or dict(LIM), cost or COST, led, **kw), led
D1, D2, D3 = date(2024,1,2), date(2024,1,3), date(2024,1,4)
