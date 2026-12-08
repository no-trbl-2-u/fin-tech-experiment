"""Loss stops on a $100k paper account traded as a virtual $2,000 (ADR-0024).
The virtual account has lost $1,000 today (50%). Real limits file. Does the governor refuse a new buy?"""
import os, shutil
from types import SimpleNamespace as NS
from datetime import date
from engine.alpaca_adapter import AlpacaPaperBroker
from engine.broker import Order
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.safety import Safety

D = "/tmp/engine-audit-proofs/s5-opus/s1"
shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
ENV = {"APCA_API_KEY_ID": "dummy", "APCA_API_SECRET_KEY": "dummy"}


class FakeTrading:
    def __init__(self, eq, last):
        self.acct = NS(equity=str(eq), cash=str(eq), last_equity=str(last))
        self.sent = []
    def get_account(self): return self.acct
    def get_all_positions(self): return []
    def submit_order(self, order_data):
        self.sent.append(order_data)
        return NS(id="x", status="accepted", filled_qty="0", filled_avg_price=None)


limits = load_limits("config/limits.yaml")
stop = os.path.join(D, "STOP_absent_dir"); os.makedirs(stop); stop = os.path.join(stop, "STOP")
led = Ledger(os.path.join(D, "l.jsonl"))
# day 1: peak 100,000 recorded
t = FakeTrading(100_000, 100_000)
b = AlpacaPaperBroker(led, limits, 2000.0, client=t, env=ENV, stop_path=stop, safety=Safety(led, limits),
                      request_builder=lambda o, c: ("REQ", o.symbol, o.qty))
print("state day1:", {k: v for k, v in b._gov_state().items() if k != "positions"})
# day 2: virtual $2,000 lost $1,000 -> account 99,000
t.acct = NS(equity="99000", cash="99000", last_equity="100000")
st = b._gov_state()
print("state day2:", {k: v for k, v in st.items() if k != "positions"})
r = b.submit(Order("SPY", "buy", 2.5, est_price=700.0, signal_date=date(2026, 12, 7)))
print("buy after virtual -50% day:", type(r).__name__, "sent:", len(t.sent))
print("EXPECTED for a $2,000 account: today_loss 1000 >= 3% x 2000 = 60 -> Rejection; "
      "cumulative loss 1000; drawdown 50% -> halt")
# Lose the whole virtual 2,000 (and more): 97,000
t.acct = NS(equity="97000", cash="97000", last_equity="97000")
r = b.submit(Order("SPY", "buy", 2.5, est_price=700.0, signal_date=date(2026, 12, 8)))
st = b._gov_state()
print("after losing $3,000 (>permanent_stop_usd 2000):", type(r).__name__, "cum_loss", st["cumulative_loss_usd"],
      "latched", st.get("permanent_stop_latched"))
