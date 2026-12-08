"""Safety's peak/drawdown/loss base under the paper run: whole $100k paper account vs the $2,000 sleeve (ADR-0024)."""
import tempfile, os
from types import SimpleNamespace as NS
from engine.ledger import Ledger
from engine.safety import Safety, HALT, PERMANENT_STOP
from engine.alpaca_adapter import AlpacaPaperBroker

class FakeClient:
    def __init__(self): self.eq = 100000.0; self.last = 100000.0
    def get_account(self): return NS(equity=str(self.eq), cash=str(self.eq), last_equity=str(self.last))
    def get_all_positions(self): return []

limits = {"mode": "paper", "permanent_stop_usd": 2000}
d = tempfile.mkdtemp(dir=os.path.dirname(__file__))
led = Ledger(os.path.join(d, "l.jsonl"))
safety = Safety(led, limits)
c = FakeClient()
b = AlpacaPaperBroker(led, limits, 2000.0, client=c, env={"APCA_API_KEY_ID": "x", "APCA_API_SECRET_KEY": "y"}, safety=safety)
st = b._gov_state()
print("day0 sleeve 2000, account", c.eq, "->", {k: st[k] for k in ("peak_equity", "derisk", "halt_latched", "cumulative_loss_usd")})
# The $2,000 sleeve falls 30% (-$600): above the 15% de-risk and the 22% halt. Account falls by the same $600.
c.last = c.eq; c.eq = 100000.0 - 600.0
st = b._gov_state()
print("sleeve -30% (2000->1400), account", c.eq, "->", {k: st[k] for k in ("peak_equity", "derisk", "halt_latched", "cumulative_loss_usd", "today_loss_usd")})
print("halt latch file exists:", safety.is_latched(HALT), "; permanent:", safety.is_latched(PERMANENT_STOP))
# Whole sleeve lost (-$2,000 = the permanent stop amount)
c.last = c.eq; c.eq = 98000.0
st = b._gov_state()
print("sleeve -100% (2000->0), account", c.eq, "->", {k: st[k] for k in ("derisk", "halt_latched", "cumulative_loss_usd", "permanent_stop_latched")})
