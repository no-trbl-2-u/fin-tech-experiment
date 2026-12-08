import tempfile
from common import *
from engine.safety import Safety
from engine.governor import load_limits
tmp = tempfile.mkdtemp()
c = Fake(equity=98000.0, last_equity=98000.0)   # the virtual $2000 fully lost: 100000 -> 98000
led = Ledger(tmp + "/l.jsonl")
lim = load_limits("config/limits.yaml")
s = Safety(led, lim)
b = AlpacaPaperBroker(led, lim, 2000.0, client=c, env=ENV, stop_path=tmp + "/nostop", safety=s, request_builder=builder)
# peak first at 100000
c.equity = 100000.0; b._gov_state()
c.equity = 98000.0
st = b._gov_state()
print("cumulative_loss_usd", st["cumulative_loss_usd"], "(virtual loss 2000 expected; permanent_stop_usd=2000)")
print("permanent_stop_latched", st["permanent_stop_latched"], "derisk", st["derisk"], "halt", st["halt_latched"])
c.last_equity = 100000.0
print("today_loss_usd", b._gov_state()["today_loss_usd"], "daily stop 3% of equity =", 0.03*98000)
